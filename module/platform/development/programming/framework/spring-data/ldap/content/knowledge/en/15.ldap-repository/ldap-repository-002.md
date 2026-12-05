# Declaring LdapRepository for an ODM Entity Class

In **SPRING_DATA_LDAP**, a Java application accesses an LDAP directory service through Spring Data LDAP, mapping entries with a DN (*Distinguished Name*), `objectClass`, and schema to Java objects. Once you have an ODM (*Object-Directory Mapping*) entity class representing an entry, you can declare an **`LdapRepository<T>`** to use Spring Data repository-style read, save, delete, and query operations without rewriting every `LdapTemplate` call.

This lesson focuses on the question: **how should an entity and repository be declared so Spring Data LDAP automatically creates a repository bean that works properly with the directory?** You will learn the required ODM annotations, the generic type of `LdapRepository`, how to configure repository scanning, practical usage examples, LDAP limitations, and how to test.

## 1. Why Use a Repository with LDAP?

Suppose the directory contains:

```text
dc=example,dc=org
└── ou=people
    ├── uid=lan
    └── uid=binh
```

An illustrative entry:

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

With `LdapTemplate`, each use case might require writing code to build an `LdapQuery`, choose a base DN, call `search`/`find`, and organize CRUD methods. With a repository, you describe the **ODM entity** once and then declare an **interface**. Spring Data generates the implementation at application startup:

```text
             PersonService
                  |
                  v
    PersonRepository extends LdapRepository<PersonEntry>
                  |
        Spring Data creates repository proxy
                  |
                  v
           LdapTemplate / ODM
                  |
                  v
             ContextSource
                  |
                  v
           LDAP directory
```

A repository is useful when business logic works with **Java entities bound to LDAP entries**, needing `findById`, `findAll`, `save`, `deleteById`, or simple finders. When you need complex queries, custom search controls, LDAP-specific paging, or mapping to non-entity DTOs, you can still combine it with `LdapTemplate`.

## 2. Requirements for Declaring an LdapRepository

Spring Data LDAP has constraints that differ from some familiar Spring Data modules:

| Component | Rule |
|---|---|
| Repository interface | `org.springframework.data.ldap.repository.LdapRepository<T>` |
| Generic type | **One type** `T` representing the ODM entity, e.g., `LdapRepository<PersonEntry>` |
| ID type | Defaults to **`javax.naming.Name`**, representing the DN |
| Required entity annotations | `@Entry` on the class; `@Id` on the DN field |
| ODM annotation package | `org.springframework.ldap.odm.annotations` |
| Connection | A `ContextSource` and `LdapTemplate` configured by Spring |
| Repository activation | Spring Boot auto-scans by configuration package, or declare `@EnableLdapRepositories` |

**Correct:**

```java
public interface PersonRepository extends LdapRepository<PersonEntry> {
}
```

**Wrong generic type for the `LdapRepository` API:**

```java
// Does not compile: LdapRepository declares only one type parameter.
// public interface PersonRepository
//         extends LdapRepository<PersonEntry, Long> { }
```

Some general Spring Data documentation uses `CrudRepository<Entity, Long>` as an example for other databases. In LDAP, the DN itself is the identifier of the ODM entity, so do not use `Long` or `String` instead of `Name` simply because the program has a `uid` field.

**Common mistake:** `@Id` used here is `org.springframework.ldap.odm.annotations.Id`, **not** `org.springframework.data.annotation.Id` or `jakarta.persistence.Id`. Marking with the wrong annotation can prevent Spring LDAP from recognizing the entity's DN.

## 3. Declaring the ODM Entity Corresponding to the Entry

With the example directory structure, set the connection base DN to `dc=example,dc=org` and use `ou=people` as the entity type's base. To map `inetOrgPerson`, the entity declares all the `objectClass` values the example expects to manage:

**`PersonEntry.java`**

```java
package com.example.ldap.model;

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
    private String fullName;

    @Attribute(name = "sn")
    private String surname;

    @Attribute(name = "mail")
    private String email;

    public PersonEntry() {
    }

    public Name getDn() {
        return dn;
    }

    public void setDn(Name dn) {
        this.dn = dn;
    }

    public String getUid() {
        return uid;
    }

    public void setUid(String uid) {
        this.uid = uid;
    }

    public String getFullName() {
        return fullName;
    }

    public void setFullName(String fullName) {
        this.fullName = fullName;
    }

    public String getSurname() {
        return surname;
    }

    public void setSurname(String surname) {
        this.surname = surname;
    }

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }
}
```

Meaning of the annotations:

- **`@Entry`** identifies the entry type via `objectClasses` and the expected branch of the entity via `base`. The `objectClass` values must match the server's schema; when creating entries, Spring LDAP uses the declared objectClasses. The example uses `inetOrgPerson`, so it includes `top`, `person`, and `organizationalPerson` per standard schema conventions.
- **`@Id`** marks the DN, of type `Name`. Its value can be `uid=lan,ou=people` relative to `ContextSource.base = dc=example,dc=org`. Do not manually append the `dc=example,dc=org` suffix when operating through a context already configured with this base.
- **`@Attribute(name = "...")`** maps a Java field to the corresponding LDAP attribute. `fullName` does not match the LDAP attribute name `cn`, so it must be specified explicitly. Fields whose names match the LDAP attribute name can also be mapped by default convention.
- **`@DnAttribute(value = "uid", index = 0)`** maps the `uid` component of the DN to the `uid` field. The `index` enables ODM to compute the DN when creating a new entity; with `@Entry.base = ou=people`, the relative DN has the form `uid=<value>,ou=people`. `@DnAttribute` is used for `String` fields.
- **A no-arg constructor** and getters/setters make the class easy to map and use in services and tests.

In the `person` schema, `cn` and `sn` are required attributes. `mail` is usually optional and in many directories can be multi-valued; this example uses `String` for the purpose of demonstrating repository declaration. If the application needs multiple emails, choose an appropriate collection type and mapping rules. Do not assume every directory uses the same schema or whether `uid` is mandatory.

**Distinguishing DN and business ID:** `uid` is an LDAP attribute value, whereas `dn` is the identity of the entry in the tree. `uid` can exist in two different containers; a DN can also change on rename/move. If you need an immutable cross-system key, look into server-specific attributes (such as `entryUUID`) rather than assuming `uid`.

## 4. Declaring the LdapRepository Interface

**`PersonRepository.java`**

```java
package com.example.ldap.repository;

import java.util.List;
import org.springframework.data.ldap.repository.LdapRepository;
import com.example.ldap.model.PersonEntry;

public interface PersonRepository extends LdapRepository<PersonEntry> {

    List<PersonEntry> findByUid(String uid);

    List<PersonEntry> findBySurname(String surname);
}
```

There is no need to write `PersonRepositoryImpl` manually. When repository scanning is active, Spring Data generates a proxy and provides the built-in methods. The finder names `findByUid`/`findBySurname` reference **the entity's Java properties**; the mapper knows `surname` maps to the LDAP attribute `sn` thanks to `@Attribute(name = "sn")`.

Notable methods:

| Method | Meaning |
|---|---|
| `findById(Name dn)` | Reads a single entry by DN, returning `Optional<PersonEntry>` |
| `existsById(Name dn)` | Checks whether an entry exists at the DN |
| `findAll()` | Retrieves entities matching the repository scope; use caution on large branches |
| `save(PersonEntry entity)` | Saves a new entity or updates via the repository/ODM mechanism |
| `deleteById(Name dn)` | Deletes an entry by DN; requires corresponding directory permissions |
| `findAll(LdapQuery q)` | Finds entities matching an `LdapQuery` |
| `findOne(LdapQuery q)` | Finds a single entity matching an `LdapQuery`; fails if multiple entries match |
| `findByUid(String uid)` | Derived finder by method name; can return multiple entries |

LDAP-specific methods like `findAll(LdapQuery)` and `findOne(LdapQuery)` are why you should extend `LdapRepository` instead of only `CrudRepository`. `LdapRepository<T>` extends Spring Data CRUD capabilities, but **does not provide repository paging and sorting the way Spring Data JPA does**.

If only a single entry matches within the search scope, you can choose a method returning `Optional<T>`; however, you must ensure the condition is truly unique and handle cases where the directory contains multiple entries with duplicate `uid`. When uniqueness is not guaranteed, `List<PersonEntry>` makes the contract clearer.

## 5. Enabling Repository Scanning and Configuring the Connection

With Spring Boot, the commonly used dependency is `org.springframework.boot:spring-boot-starter-data-ldap`. Maven example, with version managed by the Spring Boot BOM:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-ldap</artifactId>
</dependency>
```

Declare connection details in `application.yml`:

```yaml
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: cn=reader,ou=service,dc=example,dc=org
    password: ${LDAP_BIND_PASSWORD}
```

A real application needs a bind account with appropriate permissions; if using `save`/`delete` operations, the account needs write permissions in the allowed subtree. `LDAP_BIND_PASSWORD` should be supplied via environment variables or a secret manager; do not commit real values to the repository. LDAPS or StartTLS connections must validate the server certificate and hostname.

Spring Boot normally auto-scans repositories and entities in packages beneath the main application class's package. When you need to specify packages explicitly or when configuring Spring without Boot auto-configuration, declare:

**`LdapRepositoryConfiguration.java`**

```java
package com.example.ldap.config;

import org.springframework.context.annotation.Configuration;
import org.springframework.data.ldap.repository.config.EnableLdapRepositories;
import com.example.ldap.repository.PersonRepository;

@Configuration
@EnableLdapRepositories(basePackageClasses = PersonRepository.class)
public class LdapRepositoryConfiguration {
}
```

`@EnableLdapRepositories` specifies packages to scan for repository interfaces; it **does not open an LDAP connection itself**. In the Spring Boot example, `LdapContextSource` and `LdapTemplate` are auto-configured from `spring.ldap.*`. If using plain Spring Framework, you must provide `ContextSource`/`LdapTemplate` beans and appropriate configuration.

If the application has multiple `LdapTemplate` beans, you must configure the exact template used by each repository and route by LDAP source; avoid having a repository read from the wrong directory. Depending on the version and configuration method, the repository infrastructure looks for a bean named `ldapTemplate` by default.

## 6. Calling the Repository from a Service

A service only needs to inject the interface:

**`PersonService.java`**

```java
package com.example.ldap.service;

import java.util.List;
import java.util.Optional;
import javax.naming.Name;

import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Service;

import com.example.ldap.model.PersonEntry;
import com.example.ldap.repository.PersonRepository;

@Service
public class PersonService {
    private final PersonRepository people;

    public PersonService(PersonRepository people) {
        this.people = people;
    }

    public Optional<PersonEntry> findByUidDn(String uid) {
        if (uid == null || uid.isBlank()) {
            throw new IllegalArgumentException("uid must not be empty");
        }

        Name relativeDn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();

        return people.findById(relativeDn);
    }

    public List<PersonEntry> findBySurname(String surname) {
        if (surname == null || surname.isBlank()) {
            throw new IllegalArgumentException("surname must not be empty");
        }
        return people.findBySurname(surname);
    }
}
```

With `spring.ldap.base = dc=example,dc=org`, `findById` accepts a DN **relative to the context base**: `uid=lan,ou=people`. `LdapNameBuilder` escapes RDN values, such as commas or plus signs appearing in `uid`. If you pass the full DN `uid=lan,ou=people,dc=example,dc=org` as a relative name in a context that already has a base, the application may append the suffix twice and look up the wrong entry.

Note the differences:

- `findById(relativeDn)` uses a **specific DN address**; it is not a finder by the `uid` field.
- `findByUid(uid)` is a **query on the `uid` attribute**, without needing to know the exact container of the entry beforehand within the repository scope.
- `findBySurname(surname)` translates the condition on Java field `surname` into a filter on LDAP attribute `sn` according to the mapping.

Do not manually concatenate LDAP filter strings like `"(uid=" + uid + ")"` from user input. Method-name finders and `LdapQueryBuilder` handle filter construction and value escaping; when writing `@Query` manually, use valid parameter binding and pay attention to escaping for special expressions.

## 7. Querying with LdapQuery Without Writing a New Repository Method

Beyond method-name finders, `LdapRepository` also directly supports `LdapQuery`:

```java
import java.util.List;
import org.springframework.ldap.query.LdapQuery;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

// Example inside a service that has PersonRepository people injected.
LdapQuery ldapQuery = query()
        .base("ou=people")
        .attributes("uid", "cn", "sn", "mail")
        .where("objectClass").is("inetOrgPerson")
        .and("sn").is("Nguyen");

List<PersonEntry> matches = people.findAll(ldapQuery);
```

In the query, `base("ou=people")` is the search base relative to `ContextSource.base`. If the application configures `dc=example,dc=org`, the actual search scope is `ou=people,dc=example,dc=org`. The `attributes(...)` clause must include the entity attributes that need to be mapped; omitting `sn`, `cn`, or `mail` may leave the resulting object missing expected data.

`LdapQueryBuilder.where(...).is(...)` is a safe way to build LDAP filters with input values. To adjust search scope, use `searchScope(...)` when building the query; to avoid returning too much data, you can set `countLimit(...)`/`timeLimit(...)`. Place query builder options **before** `where(...)`.

**Be careful:** LDAP may have server-side result size limits and does not guarantee sort order. `findAll()` or `findAll(query)` on a branch with many users is not by default a pagination solution. If true paging is needed, look into LDAP paged-results controls and directory behavior via `LdapTemplate`/JNDI.

## 8. Creating/Updating Entities and Limitations of save

Once ODM and the repository are declared properly, entries can be handled via `save`. In the `PersonEntry` example, `uid` is annotated with `@DnAttribute(index = 0)` and `@Entry.base = ou=people`, allowing ODM to compute the DN when creating a new entity in this branch.

Example with input data **already validated and permitted**:

```java
PersonEntry person = new PersonEntry();
person.setUid("lan");
person.setFullName("Lan Nguyen");
person.setSurname("Nguyen");
person.setEmail("lan@example.org");

PersonEntry saved = people.save(person);
// With connection base dc=example,dc=org, expected DN of the entity:
// uid=lan,ou=people,dc=example,dc=org
```

When `@Id` already holds a `Name`, that is the DN ODM will use for the operation; when `@Id` is null, ODM can compute the DN from `@DnAttribute(index = ...)` and `@Entry.base` if sufficiently configured. Do not mix absolute DNs with relative DNs or arbitrarily change `uid` (an RDN component) during an update operation.

Note the preconditions before using `save`:

1. The parent entry such as `ou=people` **must exist**, and the bind account must have permission to create/modify entries in that branch.
2. Schema-required attributes such as `cn` and `sn` must have valid values; `objectClasses` must conform to the server.
3. The DN may already exist; depending on entity state and repository mechanics, the operation either creates or updates. Do not treat `save` as an *upsert* that is safe against concurrent conflicts.
4. Changing a field that participates in the DN can trigger a rename/move; design a dedicated DN-change operation when needed and check server permissions/capabilities.
5. LDAP does not natively support multi-entry ACID transactions like a relational database management system. Do not expect multiple `save`/`delete` calls to roll back together.

If the application only needs to look up users or perform read-only identity synchronization, do not grant write permissions just to use `LdapRepository`.

## 9. Common Declaration Mistakes

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Generic type error on `extends LdapRepository<PersonEntry, Long>` | `LdapRepository` accepts only one entity type | Use `LdapRepository<PersonEntry>` |
| Error creating ODM entity / ID not recognized | Wrong `@Id` import (Spring Data/JPA), DN uses `String` | Import `org.springframework.ldap.odm.annotations.Id` and use `javax.naming.Name` |
| Cannot inject `PersonRepository` | Repository not scanned, missing starter, or missing LDAP beans | Check package scanning, `@EnableLdapRepositories`, `ContextSource`/`LdapTemplate` |
| Finder returns nothing even though entry exists | Wrong `@Entry.base`, context base, scope, attribute name, or filter | Compare relative base and full DN in the directory |
| Entry creation causes schema violation | Missing `cn`/`sn`, wrong `objectClass`, or invalid attribute | Compare entity against the deployed LDAP schema |
| `save` reports entry exists/permission denied | Duplicate DN or account lacks permission | Check DN and ACLs; separate create and update clearly |
| Java field unexpectedly receives `null` | Wrong `@Attribute` name, attribute absent, or omitted by ACL/filter | Check mapping, requested attributes, and read permissions |
| Need `Pageable` but it does not work | LDAP repository does not support paging/sorting like Spring Data JPA | Use appropriate APIs and LDAP controls, possibly via `LdapTemplate` |
| Query returns multiple entries when expecting one | Attribute uniqueness is not guaranteed | Use `List` or narrow the scope and handle multiple results |

In particular, avoid copying a Spring Data JPA example and renaming the repository for LDAP while keeping `@Entity`, `@Table`, `@Id Long`, and `JpaRepository`. Spring LDAP ODM has its own model and annotations.

## 10. Testing the Repository Against a Real or Test Directory

Testing `LdapRepository` requires an LDAP directory with schema and sample data to verify both queries and mapping. You can use a supported test LDAP server or embedded directory with a minimal DIT containing `dc=example,dc=org` and `ou=people`, then load the `uid=lan,...` entry as shown at the beginning of the lesson.

An integration test (JUnit 5 + Spring Boot Test), assuming the test profile has configured the URL/base/credentials for a **test directory** and loaded the sample entry:

**`PersonRepositoryIT.java`**

```java
package com.example.ldap;

import java.util.List;
import javax.naming.Name;

import com.example.ldap.model.PersonEntry;
import com.example.ldap.repository.PersonRepository;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.ldap.support.LdapNameBuilder;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

@SpringBootTest
class PersonRepositoryIT {

    @Autowired
    PersonRepository repository;

    @Test
    void findsExistingEntryByRelativeDn() {
        Name dn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", "lan")
                .build();

        PersonEntry person = repository.findById(dn).orElseThrow();

        assertEquals("lan", person.getUid());
        assertEquals("Lan Nguyen", person.getFullName());
        assertEquals("Nguyen", person.getSurname());
    }

    @Test
    void findsEntriesByMappedSurnameAttribute() {
        List<PersonEntry> people = repository.findBySurname("Nguyen");

        assertTrue(people.stream()
                .anyMatch(person -> "lan".equals(person.getUid())));
    }
}
```

The first mistake to rule out when a test cannot find an entry is a **wrong base DN**: `spring.ldap.base`, `@Entry.base`, and the DN passed to `findById` must be consistent. Tests involving server-dependent data should use an isolated environment and clean up data per test when performing writes.

Tests should be expanded to cover these cases:

- Existing valid entry and non-existent entry; `findById` returns `Optional.empty()` when absent.
- `findBySurname` accurately reflects the `surname → sn` mapping and does not match outside `@Entry.base`.
- Creating a new entity, checking the DN computed from `@DnAttribute` and `@Entry.base`; testing duplicate DN.
- Updating a valid attribute; verifying schema/ACLs and re-read state.
- Deleting a test entry; ensuring real entries are never accidentally deleted.
- Data containing special characters in RDN/filter values; ensuring safe DN/filter construction.
- Directory connection loss, wrong bind credentials, or untrusted TLS certificate; verifying appropriate error reporting.

Testing a service with `Mockito` can verify the logic calling `repository.findById(...)`, but **does not prove** that ODM mapping, LDAP filters, or the connection work. Those behaviors require integration tests.

## 11. Self-Check Questions

1. Why is the correct interface `LdapRepository<PersonEntry>` instead of `LdapRepository<PersonEntry, Long>`?
2. Which `@Id` annotation must be imported, and why is the DN typed as `Name`?
3. With `spring.ldap.base = dc=example,dc=org` and `@Entry.base = ou=people`, how should the relative DN for `uid=lan` be constructed?
4. How does the role of `@DnAttribute(value="uid", index=0)` differ from `@Attribute(name="uid")`?
5. What are the ways Spring creates repository beans, and when is `@EnableLdapRepositories` needed?
6. How does `findById` differ from `findByUid` in terms of search condition semantics?
7. Why should `findAll()` not be used carelessly on large directories, and why can JPA-style `Pageable` not be applied directly?

**Remember:** to have a working LDAP repository, you first need a **valid ODM entity with `@Entry` and `@Id Name`**, then declare **`LdapRepository<Entity>`** and ensure Spring has `ContextSource`/`LdapTemplate` along with repository scanning. Keep relative DNs consistent with the configured base, define attribute mappings according to the actual schema, limit query scopes, and verify against a test LDAP directory.

### References

- Spring Data LDAP Reference: [Configuration](https://docs.spring.io/spring-data/ldap/reference/ldap/configuration.html), `LdapRepository<T>` rules, `Name`-typed IDs, and `@EnableLdapRepositories`.
- Spring Data LDAP API: [`LdapRepository<T>`](https://docs.spring.io/spring-data/ldap/reference/api/java/org/springframework/data/ldap/repository/LdapRepository.html), CRUD methods and `findOne/findAll(LdapQuery)`.
- Spring LDAP Reference: [Object-Directory Mapping (ODM)](https://docs.spring.io/spring-ldap/reference/odm.html), `@Entry`, `@Id`, `@Attribute`, and `@DnAttribute`.
- Spring Data LDAP Reference: [Query Methods](https://docs.spring.io/spring-data/ldap/reference/ldap/query-methods.html), method-name finders and custom queries.
- Spring Boot Reference: [LDAP and Spring Data LDAP repositories](https://docs.spring.io/spring-boot/reference/data/nosql.html#data.nosql.ldap), starter, connections, and auto-configuration.
