# CrudRepository for LDAP Entities in Spring LDAP

## 1. Lesson Objectives

In enterprise systems, an LDAP directory typically stores employee accounts, groups, organizational units, and attributes such as display name, email, and user code. When a Java application needs to read or modify these entries, Spring LDAP offers two common approaches: interacting directly via `LdapTemplate` and declaring repositories in the Spring Data style.

This lesson focuses on **`CrudRepository` for LDAP entities** in the **SPRING_LDAP** module. After studying it, you will be able to:

- Explain how an LDAP entity is mapped from an entry and why the **Distinguished Name (DN)** is the entity's identifier.
- Configure a Spring Data LDAP repository with `@Entry`, `@Id`, `@Attribute`, `@DnAttribute`, and `@EnableLdapRepositories` when needed.
- Use `save`, `findById`, `findAll`, `existsById`, `count`, `deleteById`, and `delete` with accurate LDAP semantics.
- Distinguish between `CrudRepository<T, Name>` and `LdapRepository<T>`; know when to use `LdapQuery`.
- Recognize errors related to DNs, schema, access rights, secure connections, search results, and repository limitations.

To practice safely, the examples use a simulated LDAP tree with the suffix `dc=example,dc=org`. Write and delete operations should run against a **test LDAP server** using an account granted only the necessary permissions within an allowed branch.

## 2. From LDAP Entries to Repositories

LDAP stores data as **entries** in a directory tree. Each entry has a DN and a set of attributes conforming to the LDAP schema.

Example of a user:

```ldif
dn: uid=an,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an
cn: An Nguyen
sn: Nguyen
mail: an@example.org
```

Main components:

| Component | Meaning | Example |
| --- | --- | --- |
| `uid=an` | Relative Distinguished Name (RDN), distinguishing the entry from siblings under the same parent | `uid=an` |
| `ou=people` | Branch containing users | Organizational Unit `people` |
| `dc=example,dc=org` | Suffix of the directory tree | Corresponds to the example domain `example.org` |
| `objectClass` | Declares object types and attribute constraints | `inetOrgPerson` |
| `cn`, `sn`, `mail` | Data attributes | Common name, surname, email address |

Processing flow diagram:

```text
Application Service
    |
    |  save / findById / deleteById ...
    v
PersonRepository (Spring Data LDAP)
    |
    v
Spring LDAP + Object-Directory Mapping (ODM)
    |
    v
LdapTemplate / ContextSource
    |
    |  LDAP Add / Search / Modify / Delete
    v
LDAP server: uid=an,ou=people,dc=example,dc=org
```

**`CrudRepository` does not turn LDAP into a relational database.** CRUD operations still follow DN rules, schema, ACLs, search scope, and LDAP protocol behavior. Repositories simply let the application invoke common operations through a consistent interface.

### 2.1. `CrudRepository` or `LdapRepository`?

Relevant interfaces:

```java
import javax.naming.Name;
import org.springframework.data.repository.CrudRepository;
import org.springframework.data.ldap.repository.LdapRepository;

// Only need the generic CRUD API:
interface BasicPersonRepository extends CrudRepository<DirectoryPerson, Name> {
}

// Common choice when working with LDAP:
interface PersonRepository extends LdapRepository<DirectoryPerson> {
}
```

| Characteristic | `CrudRepository<DirectoryPerson, Name>` | `LdapRepository<DirectoryPerson>` |
| --- | --- | --- |
| `save`, `findById`, `findAll`, `deleteById` | Yes | Yes |
| Key type | Explicitly passed `Name` | Fixed to `Name` |
| Searching with `LdapQuery` | No LDAP-specific overload | Provides `findOne(LdapQuery)`, `findAll(LdapQuery)` |
| Automatic paging/sorting | Not supported for LDAP | Not supported for LDAP |
| When to use | Very basic CRUD requirements | LDAP applications needing additional filtering/searching |

In modern Spring Data LDAP, `LdapRepository<T>` extends `ListCrudRepository<T, Name>`, meaning it inherits `CrudRepository` contracts while multi-element methods return `List`. In older versions, the return type of some methods may be `Iterable`; when writing code, check the API of the version in use.

**Mandatory note:** an LDAP entity must use an ID of type `javax.naming.Name` (or an appropriate subtype), not `Long`, `UUID`, or `String` as in many JPA examples. The `@Id` annotation must come from `org.springframework.ldap.odm.annotations.Id`, not `org.springframework.data.annotation.Id` or `jakarta.persistence.Id`.

## 3. Preparing Connectivity and Practice Data

The following examples assume the LDAP server already has the branch `ou=people,dc=example,dc=org`, a schema supporting `inetOrgPerson`, and a bind account with permissions to create, search, modify, and delete entries under this branch.

### 3.1. Declaring the dependency

For a Spring Boot application managing dependency versions, add the starter:

```groovy
// build.gradle
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-ldap'
}
```

The starter provides LDAP integration with Spring Data. For non-Boot projects, configure compatible Spring LDAP / Spring Data LDAP dependencies, `ContextSource`, `LdapTemplate`, and the repository enablement mechanism.

### 3.2. Configuring `application.yml`

```yaml
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: ${LDAP_BIND_DN}
    password: ${LDAP_BIND_PASSWORD}
```

- `urls` is the LDAP server address. The example uses **LDAPS** with a trusted certificate.
- `base` is the relative root of the DNs the application operates on. When `base` is already `dc=example,dc=org`, the application typically passes `uid=an,ou=people` to the repository instead of repeating the entire suffix.
- `username`/`password` come from environment variables or a secret management system; never put real passwords into source code.
- The system must trust the LDAPS server certificate. Do not disable TLS verification to "fix" connection errors.

Spring Boot can auto-configure `LdapContextSource`, `LdapTemplate`, and detect repositories in scanned packages. If the repository package lies outside the default scan area, declare the configuration:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.ldap.repository.config.EnableLdapRepositories;

@Configuration
@EnableLdapRepositories(basePackages = "com.example.directory.repository")
public class LdapRepositoryConfig {
}
```

Only add `@EnableLdapRepositories` when you need to control the scan scope or configure manually; avoid declaring two overlapping scan mechanisms unintentionally. If the application uses multiple Spring Data modules (JPA, MongoDB, LDAP), separate packages and explicitly configure which module owns which repositories.

### 3.3. Preparing the parent branch

If the `ou=people` branch does not exist yet, an administrator can create it on the test server using LDIF:

```ldif
dn: ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people
```

This example only describes the required data; how LDIF is loaded depends on OpenLDAP, ApacheDS, UnboundID, or your organization's LDAP service. If the parent branch is missing, creating `uid=an,ou=people,...` typically fails with the LDAP `noSuchObject` error.

## 4. Defining an LDAP Entity with ODM

This is what determines whether the repository understands the entry. Spring LDAP uses **Object-Directory Mapping (ODM)** to map Java fields to LDAP attributes.

```java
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
public class DirectoryPerson {

    @Id
    private Name dn;

    @Attribute(name = "uid")
    @DnAttribute(value = "uid", index = 0)
    private String uid;

    @Attribute(name = "cn")
    private String cn;

    @Attribute(name = "sn")
    private String sn;

    @Attribute(name = "mail")
    private String mail;

    public DirectoryPerson() {
    }

    public Name getDn() {
        return dn;
    }

    public String getUid() {
        return uid;
    }

    public void setUid(String uid) {
        this.uid = uid;
    }

    public String getCn() {
        return cn;
    }

    public void setCn(String cn) {
        this.cn = cn;
    }

    public String getSn() {
        return sn;
    }

    public void setSn(String sn) {
        this.sn = sn;
    }

    public String getMail() {
        return mail;
    }

    public void setMail(String mail) {
        this.mail = mail;
    }
}
```

Explanation:

1. **`@Entry`** specifies the `objectClass` values managed by the entity and the entity's `base` branch. Schema-required attributes, such as `cn` and `sn` for `person`, must have valid values before creation.
2. **`@Id private Name dn`** maps the entry's DN. In the configuration above, the relative DN is typically `uid=an,ou=people`. The suffix `dc=example,dc=org` is already in `spring.ldap.base`.
3. **`@Attribute(name = "uid")`** maps the entry's `uid` value. LDAP attribute names can differ from Java field names, so explicit declaration helps avoid confusion.
4. **`@DnAttribute(value = "uid", index = 0)`** binds `uid` to an RDN component. When the DN is not yet set and all required components can be derived, ODM can build the DN from the DN attributes and `@Entry.base`. With multiple RDN levels, `index` represents the position within the DN portion generated from fields.
5. **`@DnAttribute` does not replace `@Attribute`.** If the field must also be stored as an LDAP attribute, keep the attribute mapping; `@Transient` is only appropriate when the field does not need to be stored as its own attribute.

In the example, before calling `save` to **create a new entry**, the object has `dn == null` and a valid `uid`. After creation succeeds, ODM can assign the computed DN back onto the object. This allows the repository to distinguish new entries from existing ones.

> **Important:** `uid`, `cn`, `sn`, and `mail` must conform to the directory's schema and ACLs. Some servers enforce custom schemas, attribute syntax rules, overlays, or policies; the model above is a practice example, not a universal model for every LDAP server.

### 4.1. Choosing the right DN and avoiding suffix duplication

With `spring.ldap.base = dc=example,dc=org`, these three strings are not equivalent:

| Value | Interpretation |
| --- | --- |
| `uid=an,ou=people` | DN relative to the context base: suitable for this example |
| `uid=an,ou=people,dc=example,dc=org` | Full server DN: used when a tool requires an absolute DN |
| `uid=an` | RDN missing the `ou=people` branch when operating against the context root |

Do not construct DNs via string concatenation from user input, such as `"uid=" + input + ",ou=people"`. Characters like `,`, `+`, `=`, and other special characters have escaping rules in DNs. Use `LdapNameBuilder` to construct a valid `Name`:

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

Name dn = LdapNameBuilder.newInstance("ou=people")
    .add("uid", "an")
    .build();
// Relative DN: uid=an,ou=people
```

A DN string may look different when printed due to escaping/canonicalization rules; compare using `Name` objects and verify against the directory rather than comparing raw strings alone.

## 5. Declaring a Repository for the Entity

Create an interface under a package scanned by Spring:

```java
package com.example.directory.repository;

import com.example.directory.model.DirectoryPerson;
import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository extends LdapRepository<DirectoryPerson> {
    // No implementation needs to be written yet.
}
```

Spring Data LDAP generates the implementation at runtime. With just this interface, the application gets CRUD operations: `save`, `saveAll`, `findById`, `findAll`, `findAllById`, `existsById`, `count`, `delete`, `deleteById`, along with batch delete variants.

If you want to stick strictly to the `CrudRepository` abstraction, you can declare:

```java
import javax.naming.Name;
import org.springframework.data.repository.CrudRepository;

public interface PersonRepository extends CrudRepository<DirectoryPerson, Name> {
}
```

**Choose one of the two definitions** based on your application's needs. In the sections that follow, the lesson uses `LdapRepository<DirectoryPerson>` to get both CRUD methods and `LdapQuery` search support.

### 5.1. Table of CRUD methods

| Method | Input / Return | Meaning in LDAP |
| --- | --- | --- |
| `save(person)` | Entity → entity | Creates or updates the entry, depending on entity state |
| `saveAll(persons)` | Collection of entities → saved collection | Saves each entity; does not provide an atomic multi-entry transaction by default |
| `findById(dn)` | `Name` → `Optional<DirectoryPerson>` | Reads the entry by DN |
| `findAll()` | Multiple entities | Retrieves entries matching the configured scope and mapping; can be resource-intensive |
| `findAllById(dns)` | Multiple `Name` → multiple entities | Looks up a set of DNs |
| `existsById(dn)` | `Name` → `boolean` | Checks whether the entry exists |
| `count()` | `long` | Counts entries matching the search scope |
| `deleteById(dn)` | `Name` → `void` | Deletes the entry by DN |
| `delete(person)` | Entity → `void` | Deletes the entry identified by the entity |
| `deleteAll()` | → `void` | Bulk-deletes matching entries; extremely risky against a real directory |

Do not assume `deleteById` for a non-existent entry will always succeed silently: exception behavior depends on the implementation and situation. For `findById`, use `Optional` to represent the absent case instead of calling `get()` unconditionally.

## 6. Complete CRUD Practice

Design a service that accepts `uid` from the application layer, builds the DN with a builder, and performs CRUD through the repository. The service is responsible for validating input, enforcing operation scope, and translating errors appropriately for the caller.

```java
package com.example.directory.service;

import java.util.List;
import java.util.NoSuchElementException;
import java.util.Optional;
import javax.naming.Name;

import com.example.directory.model.DirectoryPerson;
import com.example.directory.repository.PersonRepository;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Service;

@Service
public class PersonDirectoryService {

    private final PersonRepository repository;

    public PersonDirectoryService(PersonRepository repository) {
        this.repository = repository;
    }

    // Build a Name relative to spring.ldap.base.
    private Name dnOf(String uid) {
        if (uid == null || uid.isBlank()) {
            throw new IllegalArgumentException("uid must not be blank");
        }
        return LdapNameBuilder.newInstance("ou=people")
            .add("uid", uid)
            .build();
    }

    // CREATE: initial dn is null; ODM computes DN from uid + @Entry.base.
    public DirectoryPerson create(String uid, String cn, String sn, String mail) {
        dnOf(uid); // Validate uid before writing.
        if (cn == null || cn.isBlank() || sn == null || sn.isBlank()) {
            throw new IllegalArgumentException("cn and sn are required");
        }

        DirectoryPerson person = new DirectoryPerson();
        person.setUid(uid);
        person.setCn(cn);
        person.setSn(sn);
        person.setMail(mail);
        return repository.save(person);
    }

    // READ by DN.
    public Optional<DirectoryPerson> findByUid(String uid) {
        return repository.findById(dnOf(uid));
    }

    // READ existence check.
    public boolean exists(String uid) {
        return repository.existsById(dnOf(uid));
    }

    // UPDATE a non-DN attribute of an existing entry.
    public DirectoryPerson updateMail(String uid, String newMail) {
        DirectoryPerson existing = repository.findById(dnOf(uid))
            .orElseThrow(() -> new NoSuchElementException(
                "Entry not found for uid=" + uid
            ));
        existing.setMail(newMail);
        return repository.save(existing);
    }

    // DELETE by DN.
    public void delete(String uid) {
        repository.deleteById(dnOf(uid));
    }

    // Call only on a small test tree or after limiting the dataset.
    public List<DirectoryPerson> findAllForDemo() {
        return repository.findAll();
    }
}
```

For older API versions where `findAll()` only guarantees `Iterable`, convert elements to a `List` in the service or return `Iterable`; the snippet above assumes a modern Spring Data LDAP line supporting `ListCrudRepository`.

### 6.1. Create: `save()` with a new entity

```java
DirectoryPerson created = service.create(
    "an", "An Nguyen", "Nguyen", "an@example.org"
);
System.out.println(created.getDn());
// Expected relative DN: uid=an,ou=people
```

Creation flow:

1. The application creates `DirectoryPerson`, sets `uid`, `cn`, `sn`, `mail`, and leaves `dn` unset.
2. The repository detects a new entity and invokes the corresponding LDAP add operation.
3. ODM uses `@Entry` and `@DnAttribute` to determine the DN and prepares `objectClass` and attributes.
4. The LDAP server validates schema, access permissions, DN uniqueness, and parent entry existence.
5. If successful, the entry can be read back with `findById`.

`save()` **is not an unconditional "upsert" operation**. For an entity that already has a DN, the repository typically follows the update path; if that DN does not exist yet, the update may fail instead of creating it. When the DN must be pre-assigned upfront, explicitly manage new/existing state (for instance using a `Persistable<Name>` model with an appropriate `isNew()`) or invoke `LdapTemplate.create` directly. Do not assign a DN just to force `save` to create an entry.

If `uid=an,ou=people,...` already exists, creating the same DN again can raise `entryAlreadyExists`/`nameAlreadyBound`. You can call `existsById` beforehand to produce a friendlier message, but that is only a pre-check; **the server still has to handle two concurrent creation requests**.

### 6.2. Read: `findById()`, `existsById()`, `findAll()`

```java
Optional<DirectoryPerson> person = service.findByUid("an");

person.ifPresent(p ->
    System.out.println(p.getCn() + " <" + p.getMail() + ">")
);

boolean found = service.exists("an");
```

`findById` is the right operation when the caller already knows the DN. It is not equivalent to searching by an arbitrary attribute: if `uid` is not in the RDN or entries are spread across multiple branches, a unique DN cannot be inferred from the `uid` value alone.

`findAll()` and `count()` are convenient in small examples but can trigger broad searches on large directories, returning many entries, hitting server size limits, or encountering attribute permission errors. In real applications, use scoped and filtered queries with appropriate result limits.

### 6.3. Update: load the existing entity, then `save()`

```java
DirectoryPerson changed =
    service.updateMail("an", "an.nguyen@example.org");

System.out.println(changed.getMail());
// an.nguyen@example.org
```

Here, the repository reads the exact DN before modifying `mail`. The loaded entity has `dn` set, so `save()` takes the update path. This is clearer than creating a new object containing only `uid` and `mail`: an object missing other attributes may unexpectedly alter or clear attributes depending on mapping and update behavior.

**Do not casually modify `uid` in the same flow as updating email.** `uid` is part of the DN; changing it requires renaming or moving the entry, which can affect DN references in groups, ACLs, and other applications. ODM supports handling changes to `@DnAttribute` fields in some cases, but treat that as a separate operation to be thoroughly verified against a real LDAP server.

### 6.4. Delete: delete the exact DN

```java
service.delete("an");
boolean stillExists = service.exists("an");
// Expected false if deletion succeeds.
```

Deleting an LDAP entry generally requires the entry to have no children. Under `ou=people`, a leaf user can usually be deleted if ACLs permit, whereas deleting an OU with child entries will fail or require specialized tools/privileges. In business applications, consider **disabling the account** or requiring an approval workflow before permanent deletion.

Do not use `deleteAll()` to "clean up data" on a shared directory. This method can affect a massive number of entries visible to the repository and break references in other systems.

## 7. Searching Beyond the DN Key with `LdapRepository`

`CrudRepository` excels when the ID is known. However, many LDAP tasks need to search by attributes, such as "everyone with surname Nguyen" or "a user with a specific email".

`LdapRepository<DirectoryPerson>` provides overloads taking `LdapQuery`:

```java
import java.util.List;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;

LdapQuery bySurname = LdapQueryBuilder.query()
    .base("ou=people")
    .where("sn").is("Nguyen");

List<DirectoryPerson> results = repository.findAll(bySurname);
```

Here, `base("ou=people")` is interpreted relative to the context base `dc=example,dc=org`. Searching with explicit filters and scope limits the amount of data read. If scope is configured elsewhere, verify how the query's search base combines with `@Entry.base` in your library version so you do not scan the wrong branch.

Finding a single entry:

```java
LdapQuery byUid = LdapQueryBuilder.query()
    .base("ou=people")
    .where("uid").is("an");

Optional<DirectoryPerson> one = repository.findOne(byUid);
```

`findOne(LdapQuery)` is suitable when the filter is expected to match at most one entry. If multiple entries match, the method can throw `IncorrectResultSizeDataAccessException`; do not treat `findOne` as "pick any first element".

When filter values come from users, use APIs like `.where("uid").is(userInput)` so the framework handles value escaping. Avoid direct string interpolation such as `"(uid=" + userInput + ")"`, because special characters can break the filter or cause **LDAP filter injection**. Also validate attribute names and allowed search branches; value escaping does not replace authorization.

### 7.1. Repositories do not provide JPA-style paging and sorting

Even though Spring Data offers `PagingAndSortingRepository` and `Pageable` for many data stores, **Spring Data LDAP repositories do not support paging/sorting under this common contract**. Do not add `Pageable` to an API and expect it to behave like a relational database.

For large datasets, design specifically around the capabilities of the LDAP server and protocol (such as LDAP controls for server-side sorting or paged results if supported by the server), typically using `LdapTemplate` or lower-level APIs. Verify cookie handling, query limits, and ACLs on the target server.

## 8. How `save` Works and Situations Requiring Special Attention

`save` is the most important method and also the easiest to misunderstand when coming from JPA to LDAP.

| Entity State When Calling `save` | Typical Behavior | What to Check |
| --- | --- | --- |
| `dn == null`, `@DnAttribute` sufficient to build DN | Creates entry | `@Entry.base`, RDN, schema, parent entry |
| `dn != null`, entry actually exists | Updates entry | `modify` permission, required attributes, existing data |
| `dn != null`, entry does not exist | May attempt update and fail | Do not assume automatic upsert |
| Creating new, but app pre-assigned DN | May be treated as existing entity | Control `isNew` or call `LdapTemplate.create` |
| Entity changes an RDN attribute value | Likely requires entry rename/move | DN references, ACLs, synchronization, group impact |

When you need to assign an ID manually while still using the repository to create new entries, `Spring Data` provides the `Persistable<Name>` interface with `getId()` and `isNew()`. This expresses entity lifecycle when `dn != null` is insufficient to distinguish create vs. update. The `isNew` flag must be properly updated after saving/loading the entity and **must not** be mapped as an unintended LDAP attribute; if designed poorly, subsequent saves may keep trying to create duplicate entries.

When clearer explicit operations are needed:

```java
// Lower-level ODM APIs that can be used when business logic needs to
// explicitly distinguish create and update:
ldapTemplate.create(newPerson);
ldapTemplate.update(existingPerson);
ldapTemplate.delete(existingPerson);
```

The code above illustrates `LdapTemplate` methods, assuming an injected bean and valid entity mapping. Repositories and `LdapTemplate` are complementary abstractions; an application can use both as business requirements dictate.

## 9. Testing CRUD Against an Isolated Directory

A real test must send commands to a test LDAP server with the proper schema, OUs, and bind account. Mocking the repository only proves service logic; it does not test DN mapping, attribute mapping, schema errors, SSL, or ACLs.

Example integration test with JUnit 5 and Spring Boot (assuming `PersonRepository` points to a test LDAP server with `ou=people` already present):

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;
import javax.naming.Name;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class PersonRepositoryIntegrationTest {

    @Autowired PersonDirectoryService service;
    @Autowired PersonRepository repository;

    @Test
    void createReadUpdateDelete() {
        String uid = "test" + UUID.randomUUID()
            .toString().replace("-", "").substring(0, 10);
        Name dn = null;

        try {
            DirectoryPerson created =
                service.create(uid, "Test User", "User", "old@example.org");
            dn = created.getDn();

            assertThat(dn).isNotNull();
            assertThat(repository.existsById(dn)).isTrue();
            assertThat(service.findByUid(uid)).isPresent();

            DirectoryPerson updated =
                service.updateMail(uid, "new@example.org");
            assertThat(updated.getMail()).isEqualTo("new@example.org");
            assertThat(service.findByUid(uid)).get()
                .extracting(DirectoryPerson::getMail)
                .isEqualTo("new@example.org");

            service.delete(uid);
            assertThat(service.findByUid(uid)).isEmpty();
        } finally {
            // Delete only the entry with the random uid created by this test.
            if (dn != null && repository.existsById(dn)) {
                repository.deleteById(dn);
            }
        }
    }
}
```

Additional cases to verify in an integration environment:

1. **Duplicate DN creation**: attempt to save a new entry with the same `uid`; verify the error message and directory state after failure.
2. **Missing write permissions**: bind with a read-only account; `findById` may succeed, while `save`/`deleteById` must be rejected.
3. **Missing required attributes**: omit `sn` or `cn`; the server must reject the schema-invalid entry.
4. **DNs containing special characters**: use a `uid` with a comma or plus sign in a test environment; verify the builder produces a valid DN.
5. **Non-existent results**: `findById` returns `Optional.empty()`; verify the exceptions from corresponding write/delete operations.
6. **Search scope**: ensure the repository does not read or modify entries outside `ou=people` that the application is authorized to manage.

Real tests should use an isolated LDAP server such as a testcontainer or embedded LDAP loaded with LDIF, operating on dedicated test data and cleaning up afterward. Never run `deleteAll`, bulk DN modifications, or destructive permission tests against a shared directory.

## 10. Common Errors and Troubleshooting

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| `No qualifying bean of type PersonRepository` | Repository scanning not enabled or wrong package scanned | Check starter, scan scope, `@EnableLdapRepositories` |
| Entity fails to map | Missing `@Entry`/`@Id`, or wrong `@Id` from Spring Data/JPA | Verify annotations are from `org.springframework.ldap.odm.annotations` |
| `save` on a new person reports `noSuchObject` | Attempted update on a non-existent DN; or parent OU missing | Check new-entity state, DN, and LDAP tree |
| Creation reports `entryAlreadyExists` | DN already exists | Verify unique RDN and concurrent creation flows |
| Reports `objectClassViolation` | Missing required attributes or wrong `objectClass` declaration | Compare server schema with `@Entry` |
| Reports `insufficientAccessRights` | Bind account lacks `add`, `modify`, `delete`, or `search` rights | Check ACLs on target DN and operation permissions |
| Entry not found even though LDAP has data | Used absolute DN when context already has base; wrong OU, search scope, or filter | Compare relative DN, full DN, and query scope |
| `findAll` is slow or returns incomplete data | Broad query, server limits, missing read rights, unindexed filter | Narrow base/filter, inspect server logs, design targeted queries |
| LDAPS handshake failure | Untrusted certificate or hostname mismatch | Check truststore, hostname, and server certificate |
| Deleting OU reports `notAllowedOnNonLeaf` | Entry has child entries | Inspect tree structure; do not recursively delete carelessly |

Spring LDAP translates many JNDI/LDAP errors into Spring's exception hierarchy. Business logic should catch and map **expected** errors into appropriate messages (not found, duplicate DN, insufficient permissions); avoid `catch (Exception)` and swallowing write failures. Log error codes and operation context at an appropriate level; never log bind passwords, user credentials, tokens, or unnecessary personal information.

## 11. Rules for Secure and Performant Deployment

### 11.1. Permissions and connectivity

- Separate read and write bind accounts according to business needs and apply **least privilege**. A directory lookup API should not have entry-deletion permissions.
- Use LDAPS or StartTLS according to your infrastructure; require validated certificates and manage secrets outside the source code repository.
- Block or tightly guard broad delete commands, especially `deleteAll` and `deleteAllById` with untrusted lists.
- Accept only DN branches and attribute sets permitted by business logic; validate inputs before building DNs or queries.

### 11.2. Performance and consistency

- Restrict search branches and use specific filters; avoid calling `findAll()` in user-facing requests over large directories.
- Ensure frequently filtered attributes, such as `uid` or `mail`, are indexed on the LDAP server.
- Do not assume `saveAll()` and `deleteAll()` form a global transaction. LDAP may complete part of the list and then fail; if multi-step workflows are needed, design explicit compensation or recovery mechanisms.
- LDAP is a shared data source. Data may be modified by another system between `findById` and `save`; if concurrent-overwrite protection is required, implement a strategy compatible with the LDAP server instead of assuming JPA-style optimistic locking.
- Before modifying an RDN or moving an entry, check group memberships, access policies, cached data, and applications referencing the old DN.

### 11.3. Boundaries of repositories

Repositories are best suited for CRUD on cleanly mapped entities, DN-based operations, and common LDAP searches. Reach for `LdapTemplate`, `LdapClient`, or other LDAP APIs when you need fine-grained control over search scope, controls, renaming entries, manipulating multi-valued attributes, conditional updates, or handling server-specific behavior. Do not force every directory operation into generic repository methods.

## 12. Self-Check Practice Exercise

**Context:** The branch `ou=people,dc=example,dc=org` already exists. You are given a bind account with permissions to create, read, update, and delete a set of test accounts.

**Tasks:**

1. Create `uid=lan` with `cn=Lan Tran`, `sn=Tran`, `mail=lan@example.org` via `PersonRepository.save`.
2. Use `findById` with a valid `Name` object to read it back and verify `sn`.
3. Update `mail` to `lan.tran@example.org` without changing `uid` or the DN.
4. Use `LdapRepository.findAll(LdapQuery)` to find people with `sn=Tran` under `ou=people`.
5. Delete the test entry using `deleteById`; verify `existsById` returns `false`.

**Expected outcome:** When inspected with an LDAP client, the created entry has the full DN `uid=lan,ou=people,dc=example,dc=org`, schema-valid attributes, and is updated/deleted accurately. The `dn` field on the entity uses the DN format matching the context base. If any step fails, use the troubleshooting table in Section 10 to identify the issue before retrying.

**Reflection questions:**

- Why is `CrudRepository<DirectoryPerson, Long>` wrong for Spring Data LDAP?
- What happens if you pre-assign `dn` on a new entity and then call `save`?
- Why are `findById(dn)` and searching by `mail` two different problems?
- Why does `saveAll` not mean atomic writing of the entire list?
- When should you use `LdapTemplate` instead of a repository?

## 13. Summary

`CrudRepository` provides a consistent way to perform CRUD operations on LDAP entities, yet **the DN is the ID**, **ODM governs mapping**, and **the LDAP server enforces data rules, permissions, searches, and updates**. In Spring LDAP, the practical choice is usually `LdapRepository<Entity>`: it inherits the CRUD API while adding LDAP-specific queries. For reliable implementation, explicitly control relative DNs, new/existing state during `save`, search bases, schema, TLS, ACLs, and the scope of batch operations.

### Official References

- [Spring Data LDAP — Configuration](https://docs.spring.io/spring-data/ldap/reference/ldap/configuration.html)
- [Spring Data LDAP — Usage](https://docs.spring.io/spring-data/ldap/reference/ldap/usage.html)
- [Spring Data LDAP — LdapRepository API](https://docs.spring.io/spring-data/ldap/docs/current/api/org/springframework/data/ldap/repository/LdapRepository.html)
- [Spring LDAP — Object-Directory Mapping (ODM)](https://docs.spring.io/spring-ldap/reference/odm.html)
- [Spring LDAP — Repositories](https://docs.spring.io/spring-ldap/reference/repositories.html)
- [Spring Boot — LDAP and Spring Data LDAP](https://docs.spring.io/spring-boot/reference/data/nosql.html)
