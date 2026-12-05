# Spring Data LDAP Repository and Its Relationship with Spring LDAP Core

In Java applications, the data access layer often contains interfaces like `PersonRepository` with methods such as `findById`, `save`, and `deleteById`. Spring Data LDAP brings that familiar **Repository** model to an LDAP directory. However, it **does not create a new database** and does not replace LDAP's rules. Underneath the repository, there is still Spring LDAP Core, **Object-Directory Mapping (ODM)**, `LdapTemplate`/`LdapOperations`, `ContextSource`, and ultimately the LDAP operations processed by the server.

This lesson belongs to the **Repository** chapter of **SPRING_LDAP**. Learners will distinguish between the technology layers, create an ODM entity and an `LdapRepository<T>`, configure `@EnableLdapRepositories`, write queries via method names and `LdapQuery`, understand how DNs and `save(...)` are handled, and recognize tasks where `LdapTemplate` or `LdapClient` should still be used: modifying a single multi-valued attribute value, controls, server-side paging/sorting, rename/move, and granular error handling. The lesson also covers schema, filter escaping, authentication, TLS, authorization, unit tests, and integration tests.

## 1. Three Layers: Spring LDAP Core, ODM, and Spring Data Repository

~~~mermaid
flowchart TD
    A["Controller / business logic"] --> B["PersonRepository (Spring Data LDAP)"]
    A --> C["LdapTemplate / LdapClient (Spring LDAP Core)"]
    B --> D["Repository proxy + SimpleLdapRepository"]
    D --> E["ODM ObjectDirectoryMapper"]
    D --> C
    C --> F["ContextSource / JNDI connection"]
    F --> G[("LDAP server: DIT, schema, ACL, search, modify")]
~~~

The diagram above illustrates a **complementary relationship**, not three technologies that completely replace one another:

| Component | Role | Example |
| --- | --- | --- |
| **Spring LDAP Core** | Manages connections/contexts, searches, and low-level LDAP operations | `LdapTemplate.search(...)`, `modifyAttributes(...)`, `rename(...)` |
| **Spring LDAP ODM** | Maps entries/attributes/DNs to Java objects using annotations | `@Entry`, `@Id`, `@Attribute`, `@DnAttribute` |
| **Spring Data LDAP Repository** | Generates implementations for repository interfaces, providing CRUD and query methods over ODM entities | `LdapRepository<PersonEntry>`, `findById(Name)` |
| **ContextSource** | Provides connections, URLs, base DN, and bind identity | `LdapContextSource` |
| **LDAP server** | Stores the Directory Information Tree, enforces schema, matching rules, ACLs, and returns result codes | LDAP Search, Add, Modify, Delete, Modify DN |

According to the modern API, the underlying implementation `SimpleLdapRepository<T>` is built with `LdapOperations`, `ObjectDirectoryMapper`, and the entity type. Thus, **the repository sits on top of Core and ODM**, rather than querying LDAP through a new protocol.

### When is using a repository appropriate?

- The service needs to read an entry by DN, search for a list by attribute, or save ODM entities with common CRUD operations.
- The development team wants to decouple the data access interface from mapper details and use dependency injection.
- Queries can be concisely expressed using method names or `LdapQuery`.
- The domain has a stable entry and DN representation, clearly declared using ODM annotations.

### When do you need to fall back to Core?

- When you want to directly control `ModificationItem` to add/remove **a single value** in a multi-valued attribute.
- When you want to send Server-Side Sort, Paged Results, VLV, or other LDAP controls requiring specific connection/cookie handling.
- When you want to use `SearchControls`, referrals, timeouts, or projections in ways that do not fit the repository API.
- When performing rename/move, membership updates, or handling concurrent write scenarios that require explicit semantics.
- When needing very specific operations with `DirContextAdapter`, `DirContextOperations`, or JNDI callbacks.

**There is no rule saying "if you use a repository, you are forbidden from using `LdapTemplate`."** The same service can use a repository for common lookups and Core for specialized operations, as long as both use the appropriate directory configuration and ACLs.

## 2. The LDAP Tree and DN Are the Foundation of Repositories

Suppose an LDAP server has:

~~~text
dc=example,dc=org
├── ou=people
│   ├── uid=an
│   ├── uid=binh
│   └── uid=chi
├── ou=groups
│   └── cn=developers
└── ou=services
    └── cn=app-reader
~~~

Example entry:

~~~ldif
dn: uid=an,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an
cn: Nguyen Van An
sn: Nguyen
mail: an@example.org
~~~

In an application configured with `ContextSource.base=dc=example,dc=org`, the DN passed into many Spring LDAP APIs is **relative to the base**:

~~~text
uid=an,ou=people
~~~

It corresponds to the full DN on the server:

~~~text
uid=an,ou=people,dc=example,dc=org
~~~

Three identifiers that are easily confused:

| Identifier | Example | Guarantee |
| --- | --- | --- |
| **DN** | `uid=an,ou=people,dc=example,dc=org` | Uniquely identifies an entry at that location; **can change** via rename/move |
| **UID attribute** | `uid: an` | May not be unique across multiple OUs unless the directory enforces additional policies |
| **Immutable business/server ID** | `employeeNumber: E104` or a server-supported ID | Only immutable/unique if guaranteed by the system |

**`findById` of an LDAP repository looks up by DN**, not by `uid`. A DN does not automatically become a JPA-style immutable key just because the annotation is named `@Id`.

## 3. Specific Limitations You Must Know Before Writing Code

Spring Data LDAP is not completely identical to Spring Data JPA:

| Capability or Assumption | Spring Data LDAP |
| --- | --- |
| JPA `@Entity` | Not used to map LDAP; **Spring LDAP ODM annotations** are required |
| `@Id` of type `Long` | **Incorrect** for LDAP entities; use `javax.naming.Name` |
| `LdapRepository<T, ID>` | **Incorrect number of type parameters**; the LDAP interface only takes **`T`** |
| `LdapRepository<T>` | Correct; the default ID type is `Name` |
| `findById(Name)`, `save(T)`, `deleteById(Name)` | Available via the repository API |
| `findAll(LdapQuery)`, `findOne(LdapQuery)` | Available on **`LdapRepository<T>`** |
| Derived queries like `findByUid(String)` | Supported based on entity properties and LDAP mapping |
| `Pageable`/`Page<T>`/`Sort` on repositories | **Not supported like in other database repositories** |
| JPA transactions, lazy relationships, cascades | Does not automatically provide multi-table/multi-entry ORM semantics |
| `save(...)` guarantees atomic upsert | **No**; depends on new/existing detection and LDAP operations |
| Creating an entry at a duplicate DN | The server may return `entryAlreadyExists (68)` |
| Query execution | The LDAP server applies search base, scope, schema, matching rules, and ACLs |

According to the official documentation, **LDAP repositories do not support Spring Data's paging and sorting abstractions** due to protocol specifics. If these two features are needed, implement them separately with LDAP controls and verify server support instead of adding `Pageable` to a repository method and expecting JPA-like behavior.

## 4. Declaring an Entity with Spring LDAP ODM Annotations

Repositories only support entities defined using **Spring LDAP ODM**. Example:

~~~java
package com.example.directory.model;

import javax.naming.Name;

import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.DnAttribute;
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
    @DnAttribute(value = "uid", index = 0)
    private String uid;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "sn")
    private String surname;

    @Attribute(name = "mail")
    private String email;

    public PersonEntry() {}

    public Name getDn() { return dn; }
    public void setDn(Name dn) { this.dn = dn; }

    public String getUid() { return uid; }
    public void setUid(String uid) { this.uid = uid; }

    public String getCommonName() { return commonName; }
    public void setCommonName(String commonName) {
        this.commonName = commonName;
    }

    public String getSurname() { return surname; }
    public void setSurname(String surname) { this.surname = surname; }

    public String getEmail() { return email; }
    public void setEmail(String email) { this.email = email; }
}
~~~

Role of each annotation:

- **`@Entry`** describes the LDAP object classes and base for the entity.
- **`@Id`** is the **entry's DN**, and must be attached to a field of type `javax.naming.Name` or a valid subtype.
- **`@Attribute`** maps a field to an LDAP attribute, for example `commonName` → `cn`.
- **`@DnAttribute(index=0)`** allows ODM to compute a new DN from the `uid` value and `@Entry.base` when the `dn` field is initially null.
- **Do not use `org.springframework.data.annotation.Id`** or `jakarta.persistence.Id` in an ODM entity. Spring LDAP uses its own annotation system.
- `@DnAttribute` **does not automatically exclude the field from attribute mapping**; `@Attribute` helps declare the attribute name explicitly.

With `uid="an"` and `@Entry.base="ou=people"`, the DN computed by ODM in this example is:

~~~text
uid=an,ou=people
~~~

If `ContextSource.base=dc=example,dc=org`, the corresponding entry is stored at:

~~~text
uid=an,ou=people,dc=example,dc=org
~~~

**Do not repeat the ContextSource suffix in `@Entry.base`** when this example uses a relative base. If a project has a different DIT layout, verify how DNs are computed on the library version in use.

### Why does the example use `@DnAttribute`?

Creating entries through a repository can rely on detecting a new entity from its DN/ID. For a new entity, leaving `@Id=null` and providing `uid` + `@DnAttribute(index=0)` so ODM computes the DN is a consistent approach. If you manually populate a DN for a non-existent entity and then call `save(...)`, some implementations may **treat the entity as already existing** and take the update path; therefore, `save(...)` should not be assumed to mean Add or upsert regardless of state.

If you want a **create-only operation with an explicitly constructed DN**, you can use `LdapTemplate.create(entity)` and catch duplicate-DN errors according to your business contract, or use a new-entity strategy supported and tested by the repository.

## 5. Creating a Properly Typed Repository Interface

You only need to declare an interface:

~~~java
package com.example.directory.repository;

import java.util.List;

import com.example.directory.model.PersonEntry;
import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository extends LdapRepository<PersonEntry> {

    List<PersonEntry> findByUid(String uid);

    List<PersonEntry> findByCommonName(String commonName);
}
~~~

Spring Data generates the implementation for this interface when repository scanning is enabled. There is no need to write `PersonRepositoryImpl` manually just to implement `findById` or a simple derived query.

**Watch out for generic types:** the following declarations are **wrong** because `LdapRepository` takes only one type parameter:

~~~java
// WRONG:
// public interface PersonRepository
//         extends LdapRepository<PersonEntry, String> {}

// WRONG:
// public interface PersonRepository
//         extends LdapRepository<PersonEntry, Name> {}
~~~

The correct way:

~~~java
public interface PersonRepository extends LdapRepository<PersonEntry> {
    // ID is fixed as javax.naming.Name.
}
~~~

According to the current API, `LdapRepository<T>` extends `ListCrudRepository<T, Name>`, so it provides methods like `save`, `findById`, `existsById`, `findAll`, and `deleteById`, along with two specialized overloads:

~~~java
List<PersonEntry> findAll(LdapQuery query);
Optional<PersonEntry> findOne(LdapQuery query);
~~~

The last two lines illustrate the return types on `PersonRepository`; they are **inherited from `LdapRepository`** and do not need to be redeclared.

### Derived queries use Java field names

For example, `findByCommonName("Nguyen Van An")` expresses a constraint on the Java property `commonName`. ODM knows this field corresponds to the LDAP attribute `cn` because of:

~~~java
@Attribute(name = "cn")
private String commonName;
~~~

Similarly, `findByUid("an")` searches by the `uid` attribute. **Do not confuse this with `findById`**: `findById` is the base method targeting the DN field annotated with `@Id`.

Note that `findByUid(...)` may return multiple entries across different branches if the query scope and uniqueness policy allow it. That is why the example uses `List<PersonEntry>` rather than assuming a single result.

## 6. Enabling Repositories and Configuring Connections

With Spring Boot and its LDAP data module, the common approach is to declare the starter matching your Spring Boot line (for example `spring-boot-starter-data-ldap`) so the project's dependency management selects compatible versions of Spring LDAP Core and Spring Data LDAP.

Example application configuration:

~~~yaml
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: cn=app-reader,ou=services,dc=example,dc=org
    password: ${LDAP_BIND_PASSWORD}
~~~

`LDAP_BIND_PASSWORD` must come from a controlled environment variable or secret manager. This configuration is illustrative only; never store real passwords in the repository and never disable hostname/certificate verification to "fix" TLS errors.

Enable repository scanning:

~~~java
package com.example.directory.config;

import org.springframework.context.annotation.Configuration;
import org.springframework.data.ldap.repository.config.EnableLdapRepositories;

@Configuration
@EnableLdapRepositories(
    basePackages = "com.example.directory.repository"
)
public class LdapRepositoryConfig {
}
~~~

With Spring Boot, `ContextSource` and `LdapTemplate` can be auto-configured when the appropriate dependencies are present. If the application declares custom replacement beans, verify that repositories are actually wired to the intended `LdapTemplate`.

Example of explicit Java configuration when a `ContextSource` already exists:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.LdapTemplate;

@Configuration
public class LdapTemplateConfig {

    @Bean("ldapTemplate")
    public LdapTemplate ldapTemplate(ContextSource contextSource) {
        return new LdapTemplate(contextSource);
    }
}
~~~

**Do not declare two beans with the same name `ldapTemplate` simultaneously** when Spring Boot already creates a suitable bean; the Java snippet above is only an example if the project requires explicit configuration.

By default, repository configuration looks for an `LdapTemplate` bean named `ldapTemplate`. When there are multiple directories:

~~~java
@EnableLdapRepositories(
    basePackages = "com.example.directory.repository",
    ldapTemplateRef = "peopleLdapTemplate"
)
~~~

Ensure that the `peopleLdapTemplate` bean connects to the right directory and has the proper `ContextSource.base` and permissions. The same relative `Name` can point to a different entry if `ContextSource` changes.

### Repositories do not configure security automatically

`@EnableLdapRepositories` only enables the mechanism that creates repository beans. It **does not authenticate end users on behalf of the application**, does not enforce TLS, and does not grant ACLs on the LDAP server. Those belong to connection configuration, Spring Security, and server policies.

## 7. Calling Repository CRUD Methods in a Service

Example service using `PersonRepository`:

~~~java
package com.example.directory.service;

import java.util.List;
import java.util.Optional;

import javax.naming.Name;

import com.example.directory.model.PersonEntry;
import com.example.directory.repository.PersonRepository;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Service;

@Service
public class PersonDirectoryService {

    private final PersonRepository repository;

    public PersonDirectoryService(PersonRepository repository) {
        this.repository = repository;
    }

    public Optional<PersonEntry> findByDn(String uid) {
        Name dn = personDn(uid);
        return repository.findById(dn);
    }

    public List<PersonEntry> findByUid(String uid) {
        validateUid(uid);
        return repository.findByUid(uid);
    }

    public PersonEntry createPerson(
            String uid, String name, String surname) {
        validateUid(uid);
        if (name == null || name.isBlank()
                || surname == null || surname.isBlank()) {
            throw new IllegalArgumentException("cn/sn are required");
        }

        PersonEntry person = new PersonEntry();
        // @Id remains null: ODM computes DN from @DnAttribute(index=0).
        person.setUid(uid);
        person.setCommonName(name);
        person.setSurname(surname);

        return repository.save(person);
    }

    public void deleteByDn(String uid) {
        repository.deleteById(personDn(uid));
    }

    private static Name personDn(String uid) {
        validateUid(uid);
        return LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();
    }

    private static void validateUid(String uid) {
        if (uid == null || uid.isBlank() || uid.length() > 64) {
            throw new IllegalArgumentException("Invalid uid");
        }
    }
}
~~~

Explanation:

1. `findById(personDn(uid))` targets a DN **relative to ContextSource.base**, not a bare UID string.
2. `findByUid(uid)` is an attribute query and may return multiple entries.
3. `createPerson` leaves `@Id=null` so the `save` path recognizes a new entity and ODM computes the DN from `@DnAttribute`. **Test this on your actual Spring Data LDAP version**, as details of the new/existing detection strategy can depend on the implementation and entity.
4. `deleteById` issues a mutating command to the LDAP server and must not be called from an endpoint without checking whether the user has permission to delete that principal.
5. `LdapNameBuilder` properly escapes RDN syntax; it does not replace validation and ACLs.
6. The service only illustrates three operations. A real application needs contracts for conflict handling, connection errors, auditing, and preventing access outside the intended OU.

**Do not use `repository.deleteAll()` as a test cleanup operation.** It can affect a large number of entries within the scope managed by the repository, and the LDAP server may reject deleting non-leaf entries.

## 8. Querying: Method Names, `LdapQuery`, and `@Query`

LDAP repositories offer several levels of query expressiveness. Choose the simplest level that still keeps filter/base/scope transparent.

### 8.1. Derived queries

~~~java
List<PersonEntry> findByUid(String uid);

List<PersonEntry> findByCommonName(String commonName);
~~~

Spring Data parses the method name and builds a query against the mapped properties. For operators such as `And`, `Or`, `StartingWith`, or `Containing`, only use keywords supported by your version and test the actual filter against the directory.

**Never concatenate raw input directly into a filter string.** User-supplied data must be escaped according to LDAP filter rules, not DN string rules.

### 8.2. `LdapQueryBuilder` for flexible queries

~~~java
import java.util.List;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;

public List<PersonEntry> findByExactMail(String exactMail) {
    if (exactMail == null || exactMail.isBlank()) {
        throw new IllegalArgumentException("mail is required");
    }

    LdapQuery query = LdapQueryBuilder.query()
            .base("ou=people")
            .where("mail").is(exactMail);

    return repository.findAll(query);
}
~~~

This is a method placed in a service that has a `repository` field; `.is(exactMail)` searches for an **exact email value**, not a wildcard matching all addresses in a domain. When domain-level matching is needed, define the filter, wildcard behavior, and escaping rules explicitly.

`LdapRepository<T>` supports `findAll(LdapQuery)` and `findOne(LdapQuery)`; the generic `CrudRepository<T,Name>` interface does **not** declare these two overloads.

### 8.3. `@Query` for declaring static parameterized filters

When a filter is complex yet fixed, you can use the repository annotation:

~~~java
import java.util.List;

import com.example.directory.model.PersonEntry;
import org.springframework.data.ldap.repository.LdapRepository;
import org.springframework.data.ldap.repository.Query;

public interface PersonRepository extends LdapRepository<PersonEntry> {

    List<PersonEntry> findByUid(String uid);

    @Query("(&(objectClass=inetOrgPerson)(mail=?0))")
    List<PersonEntry> findWithMail(String email);
}
~~~

`?0` is the first parameter, which Spring Data LDAP binds/encodes according to its query string mechanism. Use `@Query` for **static filters**; never allow callers to submit arbitrary unvalidated filter strings through an HTTP API.

**Be careful with SpEL in `@Query`:** the Spring Data LDAP documentation warns that value expressions may **not be automatically escaped like regular parameters**. If SpEL is used with user input, it must be evaluated and escaped appropriately for the context. For most CRUD services, prefer the builder or standard query parameters to avoid LDAP filter injection.

### Three lookup approaches are not equivalent

| Approach | Characteristics | When to use |
| --- | --- | --- |
| `repository.findById(Name)` | Looks up a **specific DN** | When the entry's name/location is known |
| `repository.findByUid(String)` | Searches by the `uid` attribute | When only the UID is known or multiple OUs may exist |
| `repository.findAll(LdapQuery)` | Explicit query with filter and base | Controlled dynamic filters |
| `LdapTemplate.search(...)` | Configures search controls, mapper, processor | Advanced queries/controls |
## 9. `save(...)` Is Not a SQL UPSERT Statement

From the application's perspective, `repository.save(person)` is very concise. However, how it maps to LDAP **depends on the entity's state**:

~~~mermaid
flowchart TD
    A["repository.save(entity)"] --> B{"Is entity detected as new?"}
    B -->|Yes| C["ODM computes DN from @DnAttribute if needed"]
    C --> D["LDAP Add/create"]
    B -->|No| E["ODM updates by DN/entity"]
    D --> F{"Schema / ACL / DN valid?"}
    E --> F
    F -->|Yes| G["Return entity"]
    F -->|No| H["Exception / LDAP error"]
~~~

In common repository implementations, "new" detection may be based on whether `@Id` already has a value; an entity implementing a custom state-management interface can also affect the execution path. Therefore, you must **verify the behavior in your project's Spring Data LDAP version** and test actual write operations.

| State | Expectation to Verify |
| --- | --- |
| New entity: `dn=null`, `uid` populated, and `@DnAttribute(index=0)` valid | ODM computes DN; the entry creation path is executed |
| New entity, but the service **assigns DN upfront** | The repository may treat it as an existing entity; Add is not guaranteed |
| Entity read from the repository: `dn != null` | Save typically takes the update path |
| Target DN was already created by someone else | LDAP Add may return `entryAlreadyExists (68)` |
| Target DN was deleted before update | LDAP Modify/Update may return `noSuchObject (32)` |
| Network timeout during write | Uncertain whether the server processed the write |

**Takeaway:** `save(...)` is a **CRUD abstraction**, not an atomic "insert if absent, update if present" guarantee in all scenarios. A request whose sole purpose is creating an account must handle DN conflicts intentionally and never silently overwrite existing data when a save fails.

### Updating a regular attribute

Example:

~~~java
import javax.naming.Name;
import java.util.NoSuchElementException;

import com.example.directory.model.PersonEntry;
import com.example.directory.repository.PersonRepository;

public void updateEmail(Name dn, String newEmail) {
    if (newEmail == null || newEmail.isBlank()
            || newEmail.length() > 254) {
        throw new IllegalArgumentException("Invalid email");
    }

    PersonEntry person = repository.findById(dn)
            .orElseThrow(() ->
                    new NoSuchElementException("Person not found"));

    person.setEmail(newEmail);
    repository.save(person);
}
~~~

This is a sample method placed in a service with a `repository` field. For an entry that was read from the directory, `@Id` is already populated. Even so, an ODM update can be affected by mapped fields and schema, so when attributes are co-managed by multiple systems, test whether the update preserves data outside the application's responsibility.

If you only want to add **one** phone number value, replacing the entire array on the entity and calling save can be dangerous. A clearer way to express an LDAP Modify operation is shown in the next section.

### Avoid changing UID/DN with a simple setter

If `uid` is annotated with `@DnAttribute(index=0)`, calling `person.setUid("an2")` on the entity can cause the computed DN to differ from the DN stored in `@Id`. In ODM, updating a field that participates in the DN can trigger move/recreate behavior depending on the library and mapping; do not treat it as a harmless attribute modification.

Changing a username, RDN, or OU requires a dedicated workflow: verifying the new DN is not taken, checking permissions on the old/new OUs, schema, group references, `deleteOldRDN` policy, and handling partial failures. Use Core `LdapTemplate.rename(oldDn,newDn)` or an appropriate tested API when the business logic genuinely requires a rename/move.

## 10. When LDAP Details Matter: Complement Repositories with Core

Suppose a group has a multi-valued attribute:

~~~ldif
dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: developers
member: uid=an,ou=people,dc=example,dc=org
member: uid=binh,ou=people,dc=example,dc=org
~~~

The application wants to add Chi to the group **without removing** An and Binh. In that case, sending an LDAP Modify to **ADD a single value** has much clearer semantics than replacing the entire `member` attribute from an old list.

~~~java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public class GroupMemberWriter {
    private final LdapTemplate ldapTemplate;

    public GroupMemberWriter(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void addMember(String groupCn, String personUid) {
        if (groupCn == null || groupCn.isBlank()
                || personUid == null || personUid.isBlank()) {
            throw new IllegalArgumentException("Invalid identifier");
        }

        // Entry DN to modify: relative to ContextSource.base.
        Name groupDn = LdapNameBuilder.newInstance("ou=groups")
                .add("cn", groupCn)
                .build();

        // Value of the member attribute: full DN on the server.
        Name memberDn = LdapNameBuilder.newInstance(
                        "ou=people,dc=example,dc=org")
                .add("uid", personUid)
                .build();

        ModificationItem addOne = new ModificationItem(
                DirContext.ADD_ATTRIBUTE,
                new BasicAttribute("member", memberDn.toString()));

        ldapTemplate.modifyAttributes(
                groupDn,
                new ModificationItem[]{addOne});
    }
}
~~~

**Key differences:**

- The repository is well suited for looking up `PersonEntry` entities by DN or attribute.
- Core can send an exact **ADD single value** operation for `member`.
- A server MODIFY command is **not** `repository.save(group)` overwriting the whole `member` set.
- The `member` value is a **full DN** according to the schema in this example; do not confuse it with the relative `groupDn` when `ContextSource.base` is configured.
- You must verify **business permissions** of the caller, LDAP ACLs, whether the target user is valid, and the `groupOfNames` constraint that forbids missing the required `member` attribute.
- Across multiple environments, do not hardcode the `dc=example,dc=org` suffix for members. Obtain the naming context from managed configuration.

This is an example of the two technology layers **cooperating**, not conflicting. A single service can inject both `PersonRepository` and `LdapTemplate`:

~~~java
@Service
public class DirectoryAccessService {
    private final PersonRepository people;
    private final LdapTemplate ldapTemplate;

    public DirectoryAccessService(
            PersonRepository people,
            LdapTemplate ldapTemplate) {
        this.people = people;
        this.ldapTemplate = ldapTemplate;
    }

    // Use people for ODM lookups.
    // Use ldapTemplate for LDAP operations requiring fine-grained control.
}
~~~

## 11. Paging and Sorting: A Clear Limitation of LDAP Repositories

In Spring Data JPA, many developers are accustomed to:

~~~java
// Example of INCORRECT expectations for Spring Data LDAP Repository:
//
// Page<PersonEntry> findAll(Pageable pageable);
// List<PersonEntry> findAll(Sort sort);
~~~

According to the official Spring LDAP documentation, the **LDAP Repository abstraction does not support paging and sorting** like other stores. Do not add `PagingAndSortingRepository` and assume Spring Data LDAP automatically sends LDAP Paged Results and Server-Side Sort controls.

The actual LDAP mechanisms are:

| LDAP Mechanism | OID | Purpose |
| --- | --- | --- |
| Simple Paged Results, RFC 2696 | `1.2.840.113556.1.4.319` | Sequentially iterate through pages using a cookie |
| Server-Side Sort, RFC 2891 (request) | `1.2.840.113556.1.4.473` | Have the server sort the result set |
| Virtual List View (VLV, request) | `2.16.840.1.113730.3.4.9` | Select a window by position in a sorted result set, if supported by the server |

To use them, inspect the corresponding processors in **Spring LDAP Core**, such as:

~~~java
org.springframework.ldap.control.PagedResultsDirContextProcessor
org.springframework.ldap.control.SortControlDirContextProcessor
org.springframework.ldap.control.VirtualListViewControlAggregateDirContextProcessor
~~~

In newer Spring LDAP versions, `ControlExchangeDirContextProcessor` classes replace some older APIs; check your version to choose the right classes. Use `LdapTemplate.search(...)` with a `DirContextProcessor` and inspect the **response control**, not just the returned list.

### Paging cookies do not guarantee snapshots

While an application reads page 1 and then page 2, entries may be added, deleted, or have their sort key modified between requests. **RFC 2696 does not provide an immutable snapshot by default**, so duplicate or missing IDs can occur. When testing synchronization, define stable IDs, dataset state, and reconciliation policies.

Some Spring LDAP paging implementations also require keeping the **same underlying LDAP connection** across a sequence of requests. The Core design must maintain the corresponding context and handle timeouts/expired cookies; repositories do not solve this automatically.

## 12. Repository Queries Do Not Replace Search Base, Scope, and LDAP Filters

A repository method can be very short:

~~~java
List<PersonEntry> findByUid(String uid);
~~~

Yet the LDAP server still executes the search according to:

- **Base:** the branch determined by ORM/ODM/query, combined with `ContextSource.base`.
- **Scope:** base entry only, one level, or entire subtree depending on the query/implementation configuration.
- **Filter:** the `uid` condition and mapped object classes.
- **Requested attributes:** the data the mapper needs to construct the entity.
- **ACLs:** the bind account's permissions determine which entries and attributes can be read.
- **Schema/matching rules:** determine whether values match.

### Avoid confusing property names with attribute names

~~~java
@Attribute(name = "cn")
private String commonName;
~~~

With this field:

~~~java
List<PersonEntry> findByCommonName(String name);
~~~

The derived query name is **`CommonName`** from the Java field; the LDAP mapping indicates that the corresponding attribute is `cn`. Do not write `findByCn(...)` if the entity does **not** actually have a `cn` property and expect the framework to guess the attribute name.

### Avoid uncontrolled wildcards and SpEL

A search endpoint should never accept raw string concatenation:

~~~java
// Do not do this:
String filter = "(uid=" + input + ")";
ldapTemplate.search(..., filter, ...);
~~~

Filters have their own syntax; characters such as `*`, `(`, `)`, `\`, and NUL inside values must be escaped according to RFC 4515. For dynamic queries, use `LdapQueryBuilder`:

~~~java
LdapQuery query = LdapQueryBuilder.query()
        .base("ou=people")
        .where("uid").is(input);
List<PersonEntry> results = repository.findAll(query);
~~~

This is **escaping for filters**, not DN escaping. When constructing a DN from input, use `LdapNameBuilder`. Neither form of escaping replaces verifying that the caller is authorized to access or modify the data.

## 13. ORM Limits: Schema, ACLs, Transactions, and Referential Integrity

The repository abstraction makes Java code shorter, but it **does not turn LDAP into a relational database**.

| Topic | Constraints When Using LDAP Repositories |
| --- | --- |
| Object classes and MUST/MAY | The LDAP server rejects entries missing `cn`/`sn` or containing attributes disallowed by schema |
| Unique DN | The target DN must not already exist when performing an Add |
| Organization-wide unique UID | Not guaranteed automatically if multiple OUs share UIDs |
| Referential integrity | Groups hold `member` as DNs; renaming a user does not always update groups automatically |
| Multi-entry transactions | A sequence of `save`/`delete` calls does not roll back like a JPA transaction |
| Optimistic locking/versioning | Do not assume JPA-style `@Version` semantics |
| Lazy loading/relations | No automatic SQL-style ORM object graph with cascades |
| Multi-valued attributes | Not a single String column; replacing the value set can wipe out other values |
| Server controls | VLV/SSS/paging are not standard repository methods |
| Exception mapping | Spring LDAP provides exceptions translated from JNDI/LDAP result codes |
| Concurrent consistency | Searching before saving does not eliminate TOCTOU; timeouts can leave an unknown outcome |

**Race condition example:** two requests both check `existsById(dn)==false`, and then both attempt to create the entry. There is no guarantee both will succeed because LDAP Add on a DN can only create one entry. Therefore, you **must catch conflicts at the write operation** rather than treating `existsById` as a lock.

### Never call `deleteAll()` carelessly

LDAP is an operational directory shared across multiple systems. Deleting all entries within a repository's scope can break logins, groups, and integrations. APIs like `deleteAll` are **dangerous write commands in production**; restrict account privileges, enforce business checks, and only delete approved DNs.

## 14. Security: Connections, Permissions, and Data Protection

A working repository configuration does not prove it is secure. Simultaneously verify:

1. **LDAPS or StartTLS**: validate the certificate chain, hostname, and CA; never disable TLS verification just to get a test environment running.
2. **Bind DN and secret**: the application connects using a service identity granted least-privilege permissions. Never hardcode passwords or print secrets to logs.
3. **LDAP ACLs**: read-only accounts must not have add/modify/delete rights; updater accounts should only write within their business branch.
4. **Caller authorization**: controllers/services must verify who is allowed to read or modify which UID; do not trust that the repository alone restricts access.
5. **DN scope**: do not allow requests to supply arbitrary raw DNs that could modify service accounts or out-of-scope OUs.
6. **Safe filters**: use builders/bound parameters; never concatenate input into filter strings.
7. **Search limits**: avoid calling unbounded `findAll()` on large directories; restrict base, filter, and time/size limits as needed.
8. **Data protection**: do not log entire entities containing emails, phone numbers, or sensitive DNs on every error.
9. **Pooling**: check connection lifecycle and avoid mixing user identities on stateful connections.
10. **Secret rotation**: verify how the context source and pool pick up rotated credentials.

### Beware of user enumeration

If an API returns details like "UID an already exists" to every caller, it can help unauthorized actors probe for accounts. Sometimes a generic response is required by policy, even if the server internally distinguishes `entryAlreadyExists` from `noSuchObject` or insufficient permissions.

## 15. Classify Errors Instead of Returning One Generic Status

| Error / Incident | Typical LDAP Code | Meaning for the Service |
| --- | --- | --- |
| DN already exists on create | `entryAlreadyExists (68)` | Conflict; do not silently overwrite |
| DN missing on update/lookup | `noSuchObject (32)` | Not found or concurrent deletion |
| Insufficient permissions | `insufficientAccessRights (50)` | Block the operation, investigate ACLs |
| Invalid object class/MUST | `objectClassViolation (65)` | Fix mapping and schema |
| Invalid attribute syntax | `invalidAttributeSyntax (21)` | Check validation |
| Constraint violation | `constraintViolation (19)` | Check SINGLE-VALUE or directory policies |
| Invalid bind credentials | `invalidCredentials (49)` | Check secret and connection identity |
| Connection/TLS timeout | No certain response | The write may have occurred; verify before retrying |
| Query returns more than one entry when expecting one | Spring `IncorrectResultSizeDataAccessException` | Enforce uniqueness/scope; do not silently pick the first element |
| Server timeout or limit exceeded | `timeLimitExceeded (3)`, `adminLimitExceeded (11)` | Narrow base/filter or change query strategy |

Example of what a service should NOT do:

~~~java
try {
    return repository.save(person);
} catch (Exception ex) {
    // WRONG: timeout, ACL, schema, and duplicate errors are masked together.
    throw new IllegalStateException("User already exists");
}
~~~

Catch specific exceptions matching your Spring LDAP version and business contract. For a write error after a timeout, the outcome can be **indeterminate**: the server may have completed the write even though the client never received the response. Do not blindly retry and treat a subsequent duplicate-DN error as proof that the first attempt failed.

## 16. Unit Testing: Verify Service Logic, Not LDAP Itself

Unit tests can use Mockito to verify that the service constructs the proper DN and calls the repository with valid inputs.

~~~java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import java.util.Optional;
import javax.naming.Name;

import org.junit.jupiter.api.Test;
import org.springframework.ldap.support.LdapNameBuilder;

class PersonDirectoryServiceTest {

    @Test
    void findByDnUsesRelativeName() {
        PersonRepository repository = mock(PersonRepository.class);
        PersonDirectoryService service =
                new PersonDirectoryService(repository);

        Name dn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", "an")
                .build();

        PersonEntry person = new PersonEntry();
        person.setDn(dn);
        person.setUid("an");

        when(repository.findById(dn))
                .thenReturn(Optional.of(person));

        Optional<PersonEntry> result = service.findByDn("an");

        assertTrue(result.isPresent());
        assertEquals("an", result.orElseThrow().getUid());
        verify(repository).findById(dn);
        verifyNoMoreInteractions(repository);
    }

    @Test
    void newPersonHasNullIdBeforeRepositorySave() {
        PersonRepository repository = mock(PersonRepository.class);
        PersonDirectoryService service =
                new PersonDirectoryService(repository);

        service.createPerson("lan", "Le Thi Lan", "Le");

        var entity = org.mockito.ArgumentCaptor
                .forClass(PersonEntry.class);
        verify(repository).save(entity.capture());

        assertNull(entity.getValue().getDn());
        assertEquals("lan", entity.getValue().getUid());
        assertEquals("Le Thi Lan",
                entity.getValue().getCommonName());
        assertEquals("Le", entity.getValue().getSurname());
    }

    @Test
    void invalidUidDoesNotCallRepository() {
        PersonRepository repository = mock(PersonRepository.class);
        PersonDirectoryService service =
                new PersonDirectoryService(repository);

        assertThrows(IllegalArgumentException.class,
                () -> service.createPerson("", "Lan", "Le"));

        verifyNoInteractions(repository);
    }
}
~~~

**Limitations of mocks:** Mockito only verifies service code. It does **not** create the repository proxy, parse derived queries, run ODM mapping, handle TLS, check schema, or enforce LDAP ACLs. In particular, testing `dn=null` before `save` **does not prove** ODM will compute the right DN against the server.

To test actual repository mechanics, use integration tests with a Spring context and a suitable LDAP test server.

## 17. Integration Testing: Cross-Checking Repository Against Core

Use a lab LDAP server with an assigned namespace, for example:

~~~text
ContextSource.base = dc=lab,dc=example,dc=org
OU                  = ou=people
Test account        = cn=app-writer,ou=services,dc=lab,dc=example,dc=org
Test entry DN       = uid=lab-001,ou=people,dc=lab,dc=example,dc=org
~~~

The lab server needs a schema supporting `inetOrgPerson`, trusted LDAPS/StartTLS connectivity, and create/read/update/delete permissions scoped only to the lab OU. Never write to a production directory.

### Scenario A — Create an entity, read it back by DN

1. Create a new `PersonEntry` with `dn=null`, `uid="lab-" + randomId`, and valid `cn` and `sn`.
2. Call `repository.save(person)` inside a real Spring context.
3. Verify `person.getDn()` is computed as `uid=...,ou=people`.
4. Call `repository.findById(person.getDn())` to read it back.
5. Use `LdapTemplate.lookupContext(person.getDn())` to cross-check `uid`, `cn`, `sn`, and DN from Core.
6. Delete only the test entry created by the test itself, ensuring cleanup uses the current DN.

Example integration test skeleton (run only when a lab LDAP server is configured):

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.UUID;
import javax.naming.Name;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;

@SpringBootTest
class PersonRepositoryIntegrationTest {

    @Autowired PersonRepository repository;
    @Autowired LdapTemplate ldapTemplate;

    @Test
    void saveAndCoreLookupReferToSameEntry() {
        String uid = "lab-" + UUID.randomUUID()
                .toString().replace("-", "");

        PersonEntry person = new PersonEntry();
        person.setUid(uid);
        person.setCommonName("Lab Person");
        person.setSurname("Person");

        Name createdDn = null;
        try {
            PersonEntry saved = repository.save(person);
            createdDn = saved.getDn();
            assertNotNull(createdDn);

            PersonEntry reloaded = repository.findById(createdDn)
                    .orElseThrow();

            assertEquals(uid, reloaded.getUid());

            DirContextOperations viaCore =
                    ldapTemplate.lookupContext(createdDn);
            assertEquals(uid,
                    viaCore.getStringAttribute("uid"));
        } finally {
            if (createdDn != null) {
                repository.deleteById(createdDn);
            }
        }
    }
}
~~~

This is an **illustrative skeleton**: use it only against a lab directory, verify the assigned OU, and ensure cleanup only affects the test entry. When `save` succeeds on the server but returns an error afterward, cleanup relying solely on `createdDn != null` may not suffice; real infrastructure tests need UID/identifier matching to clean up uncertain writes.

### Scenario B — Querying by attribute

- Create two entries with the same `cn` but different UIDs.
- Call `repository.findByCommonName(...)` and verify both are returned.
- Call `findById(dn)` to verify each entry has its own distinct DN.
- With inputs containing `*`/`(`/`)`, verify that the filter builder/binding does not alter the search semantics.

### Scenario C — Error verification

| Scenario | Expectation |
| --- | --- |
| Attempt to create a duplicate DN | Appropriate conflict, no silent overwrite |
| Read-only account calls `save` | Rejected by LDAP ACL |
| Missing `cn` or `sn` | Server enforces schema, operation fails |
| Search UID across multiple OUs | Do not assume a single unique result |
| Entity missing `@Id` from the right package | ODM/repository does not work as expected |
| Misconfigured `@DnAttribute(index)` | Wrong computed DN or invalid mapping |
| Changing UID alters RDN | Do not treat as a normal attribute update |
| Request times out after sending Add | Do not retry unconditionally |
| Calling `findAll()` on a large OU | Evaluate size/time/admin limits; do not treat as paging |

### Scenario D — Proving Core's distinct capabilities

1. Create a group entry in the lab OU with two members.
2. Use `LdapTemplate.modifyAttributes(...)` to send **ADD one** `member` value.
3. Read back via Core and confirm both existing values **and** the new value are present.
4. Do not use `repository.save(group)` to overwrite the whole value set from a stale snapshot when you only want to add one member.

**Distinguishing the two test levels:** unit tests verify call paths and validation; integration tests verify ODM, repository proxies, LDAP connectivity, schema, ACLs, and real server outcomes.

## 18. Practice Exercise: Choosing the Right LDAP Access Layer

Suppose an employee management application has `ContextSource.base=dc=example,dc=org`, entity `PersonEntry`, and repository:

~~~java
public interface PersonRepository
        extends LdapRepository<PersonEntry> {
    List<PersonEntry> findByUid(String uid);
}
~~~

### Questions

1. Is `LdapRepository<PersonEntry, String>` a valid declaration?
2. In an LDAP repository, what type does `findById` accept?
3. Which package must the entity's `@Id` annotation belong to?
4. To find all entries with `uid=an`, should you use `findById("an")` or `findByUid("an")`?
5. If the same UID appears in two OUs, how many entries can `findByUid` return?
6. For a new entity with `@DnAttribute(index=0)` and `@Id=null`, what can `save` do?
7. Why should assigning a DN upfront and calling `save` not be assumed to perform an Add?
8. To add one `member` value to a group without removing other members, which API should you use?
9. Do LDAP repositories support `Page<PersonEntry> findAll(Pageable)` like JPA?
10. Is `findAll(LdapQuery)` an API of generic `CrudRepository` or `LdapRepository`?
11. Does `@EnableLdapRepositories` automatically guarantee that LDAP has TLS enabled and valid ACLs?
12. Why does a passing Mockito test not prove that the repository proxy and LDAP schema are correct?

### Answers with Explanations

| Question | Answer |
| --- | --- |
| 1 | No; `LdapRepository` has only one type parameter: `LdapRepository<PersonEntry>` |
| 2 | `javax.naming.Name` — a DN, not a bare UID |
| 3 | `org.springframework.ldap.odm.annotations.Id` |
| 4 | `findByUid("an")` searches by attribute; `findById` requires a DN |
| 5 | Possibly multiple entries if the scope and server policies allow it |
| 6 | ODM can compute the DN and the repository takes the entry creation path, if the mapping is valid |
| 7 | Implementations typically rely on ID/new-vs-existing state; a pre-populated DN can cause save to pick update |
| 8 | `LdapTemplate.modifyAttributes(Name, ModificationItem[])` with `ADD_ATTRIBUTE` for the specific value |
| 9 | Not through the current Spring Data LDAP repository abstraction; use LDAP controls via Core |
| 10 | A specialized overload on `LdapRepository<T>` |
| 11 | No; you must configure `ContextSource`, TLS, secrets, service bind, LDAP ACLs, and caller authorization |
| 12 | Mocks do not execute ODM mapping, query derivation, the LDAP server, schema, or ACLs |

### Architecture Selection Exercise

Choose **Repository**, **Core**, or **Combined**:

| Requirement | Appropriate Approach |
| --- | --- |
| Look up a person by a specific DN | Repository `findById` |
| Find people with a given UID | Repository derived query or `LdapQuery` |
| Build a dynamic filter across multiple criteria | Repository `findAll(LdapQuery)` or Core |
| Add a single member DN to a group | Core `modifyAttributes` with single-value ADD |
| Search 100,000 entries with paging and server-side sorting | Core with verified Paged Results + Sort controls |
| Rename a user from OU A to OU B | Core rename/move with schema/ACL checks and a reference update plan |
| Read an ODM entity and update a standard email field | Repository `findById` + `save`, after authorization checks |
| Ensure TLS, auditing, and authorization | Overall architecture and configuration; no single repository method replaces this |

## 19. Production Repository Checklist

- [ ] Understand the **Spring Data LDAP Repository → ODM/Core → ContextSource → LDAP server** architecture.
- [ ] Entities use `@Entry`, `org.springframework.ldap.odm.annotations.Id` with a `Name` field, and valid attribute mappings.
- [ ] Interfaces declare **`LdapRepository<T>`** with one type parameter, without a `String` ID type.
- [ ] Enable repository scanning with `@EnableLdapRepositories` or the appropriate configuration.
- [ ] Verify repositories use the intended `ldapTemplate` bean, ContextSource, URL, base DN, and bind identity.
- [ ] Distinguish DN-based queries (`findById`) from attribute-based queries (`findByUid`).
- [ ] For new entities, understand the DN computation strategy and how `save` detects new vs. existing; write integration tests.
- [ ] Do not assume `save` is an atomic upsert and do not mutate RDN fields carelessly.
- [ ] Know that **LDAP Repositories do not support JPA-style paging/sorting**; use controls via Core when required.
- [ ] Use `LdapTemplate` or `LdapClient` for specialized operations, especially modifying multi-valued attributes and renaming.
- [ ] Use DN builders and filter builders in the right context; never concatenate raw input strings unsafely.
- [ ] Enforce business authorization, LDAP ACLs, LDAPS/StartTLS, certificate validation, and secret management.
- [ ] Never call `findAll`/`deleteAll` over large scopes without evaluating limits and impact.
- [ ] Have unit tests for services and integration tests for Spring repository/ODM/Core against a lab LDAP server.
- [ ] Handle conflicts, missing DNs, schema errors, ACL failures, and indeterminate timeouts.

## 20. Key Takeaways

- **Spring Data LDAP Repository is an abstraction layered on top of Spring LDAP Core and ODM**, reducing boilerplate for common CRUD/query operations without changing LDAP server semantics.
- **`LdapRepository<T>` uses a `javax.naming.Name` DN as its ID**. Entities must use Spring LDAP ODM annotations, not JPA or Spring Data `@Id`.
- **`@EnableLdapRepositories`** activates repository scanning; repositories use the configured `LdapTemplate`/`ContextSource` to access the directory.
- **`findById` is a DN lookup; `findByUid` is an attribute search**, which can return multiple entries if UIDs are not guaranteed unique within the scope.
- **`save(...)` is not an automatic upsert**. Null DNs, `@DnAttribute`, and new-entity detection strongly affect Add vs. Update behavior.
- **LDAP repositories do not support Spring Data-style paging/sorting**. For Paged Results, Server-Side Sort, VLV, Modify DN, or modifying multi-valued attributes, use Core.
- **Schema, ACLs, TLS, DN/filter escaping, timeouts, and concurrency remain the responsibility of the application and server** even when the repository interface is concise.
- **Test both layers**: use mocks to verify business logic, and a lab LDAP server to verify repository proxies, ODM mapping, ACLs, and real data.

### References

- [Spring LDAP — Repositories](https://docs.spring.io/spring-ldap/reference/repositories.html)
- [Spring Data LDAP — Configuration](https://docs.spring.io/spring-data/ldap/reference/ldap/configuration.html)
- [Spring Data LDAP — LdapRepository API](https://docs.spring.io/spring-data/ldap/docs/current/api/org/springframework/data/ldap/repository/LdapRepository.html)
- [Spring Data LDAP — Query Methods](https://docs.spring.io/spring-data/ldap/reference/ldap/query-methods.html)
- [Spring Data LDAP — EnableLdapRepositories API](https://docs.spring.io/spring-data/ldap/docs/current/api/org/springframework/data/ldap/repository/config/EnableLdapRepositories.html)
- [Spring LDAP — Object-Directory Mapping](https://docs.spring.io/spring-ldap/reference/odm.html)
- [Spring LDAP — Processing the DirContext](https://docs.spring.io/spring-ldap/reference/processing-the-dircontext.html)
- [Spring Boot — LDAP Auto-configuration](https://docs.spring.io/spring-boot/reference/data/nosql.html)
- [RFC 4511 — Lightweight Directory Access Protocol](https://www.rfc-editor.org/rfc/rfc4511)
- [RFC 4512 — LDAP Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512)
- [RFC 4515 — LDAP Search Filter String Representation](https://www.rfc-editor.org/rfc/rfc4515)
- [RFC 2696 — Simple Paged Results](https://www.rfc-editor.org/rfc/rfc2696)
- [RFC 2891 — Server Side Sorting](https://www.rfc-editor.org/rfc/rfc2891)
