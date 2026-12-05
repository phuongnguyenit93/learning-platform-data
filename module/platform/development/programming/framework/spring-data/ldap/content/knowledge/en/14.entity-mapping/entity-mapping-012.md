# Object Instantiation Requirements and Limitations with Immutable Models

> **Chapter:** Entity Mapping  
> **Module:** SPRING_DATA_LDAP — accessing LDAP directory services via Spring Data LDAP using the repository model and mapping hierarchical entries to Java; understanding DNs, `objectClass`, schemas, repository/`LdapTemplate` queries, CRUD, safe filters, connection security, and directory testing.

## Learning Objectives

After this lesson, you will be able to:

1. Describe the Spring LDAP Object-Directory Mapping (ODM) lifecycle when reading an LDAP entry into a Java object.
2. Identify constructor and field mapping requirements for an ODM entity.
3. Explain why Java records, constructor-only classes, and `final` fields are not directly suited to default ODM.
4. Use `@Entry`, `@Id`, `@Attribute`, `@DnAttribute`, and `@Transient` accurately.
5. Separate the mutable entity used at the LDAP layer from the immutable domain model used in business logic.
6. Explicitly convert between ODM entities, immutable records, and command objects.
7. Handle DNs, optional attributes, multi-valued attributes, and conversions.
8. Test instantiation, reads, writes, updates, and entity model limitations.

## 1. The Problem: Domain Wants Immutability, ODM Needs to Materialize Entities

An employee management application wants to represent profiles with an immutable type:

```java
public record Person(
    Name dn,
    String uid,
    String commonName,
    String email
) {}
```

Records offer many advantages in the domain layer: data is passed explicitly, fields cannot change after creation, and `equals`/`hashCode` and accessors are generated automatically. However, when using Spring LDAP ODM, the question is not just whether Java can construct this object, but also:

- How does ODM create an instance?
- By what mechanism are DNs and LDAP attributes populated into the object?
- Does the object have a suitable constructor?
- Can fields be assigned by the mapper after construction?
- Can the entity be written back to the directory?

Spring LDAP ODM uses Spring LDAP's own mapping model. It does not automatically apply Spring Data Commons' full constructor materialization mechanism found in other modules.

**Design decision for this lesson:** use a mutable ODM entity with a public no-argument constructor and mapper-assignable fields. After reading from LDAP, convert the entity into an immutable domain record. When writing, convert the command/domain object into a new ODM entity.

That way, the LDAP integration layer satisfies ODM's materialization requirements while business logic continues to use immutable types.

## 2. Distinguishing Spring LDAP ODM from Object Mapping in Other Spring Data Modules

The name Spring Data LDAP easily leads learners to assume entities materialize identically to Spring Data JDBC, MongoDB, or other modules using Spring Data Commons object mapping.

Separate the two mechanisms:

| Mechanism | Role | Instantiation Behavior to Understand |
| --- | --- | --- |
| **Spring LDAP ODM** | Maps LDAP entries to classes annotated in `org.springframework.ldap.odm.annotations` | Default mapper requires entities to have a public no-argument constructor and assigns data to fields |
| **Spring Data Commons object mapping** | Shared mapping mechanism used by several Spring Data modules | Can pick constructors/factory methods, record canonical constructors, and property population per its own rules |
| **Custom mappers** (`ContextMapper`, `AttributesMapper`) | Converts LDAP data into application-defined Java types | The application invokes an appropriate constructor or factory method itself |

Spring LDAP ODM provides object mapping methods on `LdapOperations`, for example:

- `findByDn(Name dn, Class<T> clazz)`;
- `findOne(LdapQuery query, Class<T> clazz)`;
- `find(LdapQuery query, Class<T> clazz)`;
- `findAll(Class<T> clazz)`;
- `create(Object entry)`, `update(Object entry)`, and `delete(Object entry)`.

`LdapTemplate` uses `ObjectDirectoryMapper` to perform mapping. Managed entities must use Spring LDAP's ODM annotations. Spring Data LDAP repositories also build on this model; repository documentation requires `org.springframework.ldap.odm.annotations.Id`, not Spring Data's `@Id` annotation.

This is a critical point: **do not take immutable constructor mapping guides from another Spring Data module and apply them directly to Spring LDAP ODM.**

Sources: [Spring LDAP — Object-Directory Mapping](https://docs.spring.io/spring-ldap/reference/odm.html), [Spring Data LDAP — Repository Configuration](https://docs.spring.io/spring-data/ldap/reference/ldap/configuration.html), [Spring Data — Object Mapping Fundamentals](https://docs.spring.io/spring-data/ldap/reference/data-commons/4.2/object-mapping.html).

## 3. Instantiation and Mapping Lifecycle of Default ODM

When `LdapTemplate` materializes an entry into an ODM entity, the main steps can be visualized as:

```mermaid
flowchart TD
    A["LDAP Search / Lookup"] --> B["Receive DN, objectClass, and attributes"]
    B --> C["Check @Entry / @Id metadata"]
    C --> D["Instantiate entity via public no-arg constructor"]
    D --> E["Assign DN to @Id field"]
    E --> F["Read field mappings"]
    F --> G["Convert LDAP value to Java type"]
    G --> H["Assign value to field"]
    H --> I["Return ODM entity to application"]
    I --> J["Validate and convert to immutable domain object"]
```

With the default `ObjectDirectoryMapper`, an entity must have a **public zero-argument constructor**. The mapper instantiates the object first, then populates the DN and mapped fields. This differs from constructor materialization, where all data is passed into the constructor upfront.

This leads to several consequences:

- A parameterized-only constructor cannot replace the no-argument constructor ODM requires.
- A `final` field is not a suitable write target for the mapper to assign after object creation.
- Invariants checked inside the constructor will not yet reflect final state, since fields are populated afterward.
- The entity needs field types compatible with LDAP values or appropriate converters.
- Non-LDAP fields must be marked with `@Transient`.

Treat an ODM entity as an integration data structure whose lifecycle is managed by the mapper. Do not put all business invariants into this entity's constructor.

## 4. Required Annotations and Data Types

### 4.1. `@Entry`: declaring object classes

`@Entry` is placed at the class level to describe the LDAP `objectClass` values managed by the entity:

```java
@Entry(
    base = "ou=people",
    objectClasses = {
        "inetOrgPerson",
        "organizationalPerson",
        "person",
        "top"
    }
)
public class PersonEntry {
    // fields
}
```

`base` is the root DN portion relative to `ContextSource`'s base path. `objectClasses` must match the schema and entry type being managed.

If the class maps attributes belonging to `inetOrgPerson`, declare the corresponding object classes in the inheritance chain used by the directory. When creating a new entry, ODM uses the object classes declared in `@Entry`; the server still validates the schema and mandatory attributes.

Do not declare object classes based solely on Java class names. Inspect actual LDIF and the schema on the target directory.

### 4.2. `@Id`: DN must use `Name`

The `@Id` field represents the entry's Distinguished Name and must have type `javax.naming.Name` or an appropriate subtype:

```java
@Id
private Name dn;
```

Do not use `String` for an ODM `@Id` field simply because DNs are commonly displayed as strings. DNs have RDN structure and escaping; `Name` preserves the proper representation for LDAP operations.

Spring Data LDAP repositories also use `Name` as the default ID type for ODM entities.

### 4.3. `@Attribute`: mapping LDAP attributes

`@Attribute` is used when the Java field name differs from the LDAP attribute name or when type/syntax declarations are needed:

```java
@Attribute(name = "cn")
private String commonName;

@Attribute(name = "mail")
private String email;
```

Without an annotation altering the mapping, fields are normally mapped by their field name. Therefore, inspect every field in the class: an internal field whose name happens to match an LDAP attribute could accidentally be written to the directory.

### 4.4. `@DnAttribute`: extracting values from RDNs

`@DnAttribute` extracts a value from a DN component instead of merely reading a regular attribute:

```java
@DnAttribute(value = "uid")
private String uid;
```

Only `String` fields are supported for `@DnAttribute`. Components can be selected by RDN name or by `index`. When `index` is used, the `value` name is ignored.

`@DnAttribute` does not automatically exclude the field from attribute mapping. The field is still mapped as an LDAP attribute by field name unless also annotated with `@Transient`.

If you want to capture a value from the DN without writing it as a separate LDAP attribute:

```java
@DnAttribute(value = "ou")
@Transient
private String organizationalUnit;
```

When you need ODM to compute DNs automatically for create/update, declare DN components with `@DnAttribute(index = ...)` in the exact order used by your Spring LDAP version. When that mechanism is not needed, explicitly assigning `Name` to the `@Id` field is easier to control.

### 4.5. `@Transient`: excluding fields from persistence mapping

```java
@Transient
private String displayLabel;
```

Use `@Transient` for computed fields, local caches, UI data, or fields with no corresponding LDAP attribute.

## 5. Building an Instantiable ODM Entity

Example employee entry:

```ldif
dn: uid=linh,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: linh
cn: Linh Nguyen
sn: Nguyen
mail: linh@example.org
telephoneNumber: +84-28-5550-1001
```

ODM entity:

```java
package com.example.directory.ldap;

import java.util.ArrayList;
import java.util.List;

import javax.naming.Name;

import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.DnAttribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;
import org.springframework.ldap.odm.annotations.Transient;

@Entry(
    base = "ou=people",
    objectClasses = {
        "inetOrgPerson",
        "organizationalPerson",
        "person",
        "top"
    }
)
public class PersonEntry {

    @Id
    private Name dn;

    @DnAttribute(value = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "sn")
    private String surname;

    @Attribute(name = "mail")
    private String email;

    @Attribute(name = "telephoneNumber")
    private List<String> telephoneNumbers = new ArrayList<>();

    @Transient
    private String displayLabel;

    // Default ODM needs a public zero-argument constructor.
    public PersonEntry() {
    }

    public Name getDn() { return dn; }
    public void setDn(Name dn) { this.dn = dn; }

    public String getUid() { return uid; }
    public void setUid(String uid) { this.uid = uid; }

    public String getCommonName() { return commonName; }
    public void setCommonName(String commonName) { this.commonName = commonName; }

    public String getSurname() { return surname; }
    public void setSurname(String surname) { this.surname = surname; }

    public String getEmail() { return email; }
    public void setEmail(String email) { this.email = email; }

    public List<String> getTelephoneNumbers() { return telephoneNumbers; }
    public void setTelephoneNumbers(List<String> values) {
        this.telephoneNumbers = values;
    }

    public String getDisplayLabel() { return displayLabel; }
    public void setDisplayLabel(String displayLabel) {
        this.displayLabel = displayLabel;
    }
}
```

Points to note:

- `PersonEntry` is `public` and has a `public` no-argument constructor.
- The `dn` field uses `Name`, not `String`.
- `uid` is extracted from the `uid` RDN and simultaneously mapped by field name to the `uid` LDAP attribute.
- `telephoneNumbers` is a collection for a multi-valued attribute.
- `displayLabel` is not written to LDAP because of `@Transient`.
- Fields are non-`final` so the mapper can assign values after instantiation.

ODM uses field metadata for mapping. Getters/setters are useful for application code, though you should not assume having setters lets you omit the no-arg constructor or use `final` fields.

## 6. Why Constructor-Only Classes and Records Do Not Fit Directly

### 6.1. Parameterized-only constructors

Example:

```java
@Entry(objectClasses = {"inetOrgPerson", "person", "top"})
public class ImmutablePersonEntry {

    @Id
    private final Name dn;

    private final String uid;
    private final String commonName;

    public ImmutablePersonEntry(
            Name dn,
            String uid,
            String commonName) {
        this.dn = dn;
        this.uid = uid;
        this.commonName = commonName;
    }
}
```

This class lacks a public no-argument constructor. Default ODM cannot instantiate it under its required lifecycle. When the class is managed, metadata validation may report the entity lacks a zero-argument constructor; if it reaches instantiation, instance creation will fail as well.

### 6.2. Java records

```java
@Entry(objectClasses = {"inetOrgPerson", "person", "top"})
public record PersonRecord(
    @Id Name dn,
    String uid,
    @Attribute(name = "cn") String commonName
) {}
```

A record only has a canonical constructor; its components are `final`. Records work well when the application instantiates objects directly via constructors, but are not direct ODM entities for default `ObjectDirectoryMapper`.

### 6.3. `final` fields are not a solution

Certain reflection techniques can mutate some `final` fields under specific JVM conditions. Never rely on such behavior as a persistence contract:

- ODM assigns fields after the constructor runs;
- `final` fields are designed to remain unchanged after object creation;
- `final` field accessibility can be affected by runtime/module access controls;
- the object's constructor may already have computed invariants from initial values;
- results can vary across JDKs and deployment environments.

**Do not design ODM entities assuming reflection can mutate every `final` field.**

## 7. Keeping the Domain Model Immutable with a Mapping Layer

You do not need to make domain objects mutable just to satisfy ODM. Separate the two types:

- `PersonEntry`: mutable, belongs to the LDAP adapter and conforms to ODM.
- `Person`: immutable, belongs to the application/domain layer.

Example domain record:

```java
package com.example.directory.domain;

import java.util.List;
import javax.naming.Name;

public record Person(
    Name dn,
    String uid,
    String commonName,
    String surname,
    String email,
    List<String> telephoneNumbers
) {
    public Person {
        telephoneNumbers = telephoneNumbers == null
            ? List.of()
            : List.copyOf(telephoneNumbers);
    }
}
```

One-way mapper from ODM entity to domain object:

```java
package com.example.directory.mapping;

import com.example.directory.domain.Person;
import com.example.directory.ldap.PersonEntry;

public final class PersonMapper {

    private PersonMapper() {
    }

    public static Person toDomain(PersonEntry entry) {
        return new Person(
            entry.getDn(),
            entry.getUid(),
            entry.getCommonName(),
            entry.getSurname(),
            entry.getEmail(),
            entry.getTelephoneNumbers()
        );
    }
}
```

The application queries with `LdapTemplate` and converts results immediately:

```java
package com.example.directory.service;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

import java.util.List;

import org.springframework.ldap.core.LdapOperations;
import org.springframework.stereotype.Service;

import com.example.directory.domain.Person;
import com.example.directory.ldap.PersonEntry;
import com.example.directory.mapping.PersonMapper;

@Service
public class PersonDirectoryService {

    private final LdapOperations ldap;

    public PersonDirectoryService(LdapOperations ldap) {
        this.ldap = ldap;
    }

    public List<Person> findBySurname(String surname) {
        List<PersonEntry> entries = ldap.find(
            query()
                .base("ou=people")
                .where("objectClass").is("inetOrgPerson")
                .and("sn").is(surname),
            PersonEntry.class
        );

        return entries.stream()
            .map(PersonMapper::toDomain)
            .toList();
    }
}
```

From the moment conversion finishes, the rest of the application receives only immutable `Person` instances. Never let `PersonEntry` leak into controllers, message events, or business services.

### Why is this separation valuable?

1. The ODM mapper gets a class matching its instantiation and field-population model.
2. The domain object gets a constructor that enforces invariants.
3. The application cannot accidentally mutate data after reading.
4. Changes to LDAP annotations do not force changes to public domain APIs.
5. LDAP can be swapped for another data source without changing domain types.

## 8. When ODM Is Not Needed: Map LDAP Results Directly to an Immutable Record

If a use case is read-only and does not need `LdapTemplate.find(..., Entity.class)`, you can use `ContextMapper` or `AttributesMapper` to call the record's constructor directly.

Example:

```java
import static org.springframework.ldap.query.LdapQueryBuilder.query;

import java.util.List;

import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapOperations;

public class PersonReadRepository {

    private final LdapOperations ldap;

    public PersonReadRepository(LdapOperations ldap) {
        this.ldap = ldap;
    }

    public List<Person> findByUid(String uid) {
        return ldap.search(
            query()
                .base("ou=people")
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(uid)
                .attributes("uid", "cn", "sn", "mail"),
            (ContextMapper<Person>) context -> {
                DirContextOperations entry =
                    (DirContextOperations) context;

                return new Person(
                    entry.getDn(),
                    entry.getStringAttribute("uid"),
                    entry.getStringAttribute("cn"),
                    entry.getStringAttribute("sn"),
                    entry.getStringAttribute("mail"),
                    List.of()
                );
            }
        );
    }
}
```

This is application-written mapping, not ODM. The record's constructor is invoked directly, so that record needs no zero-argument constructor.

If multi-valued attributes are needed, read them through appropriate `DirContextOperations`/JNDI attribute APIs and convert explicitly. Do not replace multi-valued data with `List.of()` in production when the use case needs them.

### Which approach to choose?

| Need | Choice |
| --- | --- |
| Entry CRUD via `LdapTemplate.create`/`update`/`delete` | ODM entity |
| Spring Data LDAP repository | ODM entity with Spring LDAP annotations |
| Read-only projection to a record | `ContextMapper`/`AttributesMapper` |
| Domain model with invariants and immutable collections | Immutable record/class in the domain layer |
| Mapping binary or specialized types | ODM + converters, or custom mapper |
| Keeping LDAP annotations out of the domain | Keep annotations on the adapter entity |

## 9. Creating and Updating Entries: Converting Commands to ODM Entities

For write operations, the application should accept a command/domain object, validate the data, and create a new `PersonEntry`.

Command example:

```java
package com.example.directory.domain;

public record CreatePersonCommand(
    String uid,
    String commonName,
    String surname,
    String email
) {}
```

Mapper from command to ODM entity:

```java
package com.example.directory.mapping;

import javax.naming.Name;

import org.springframework.ldap.support.LdapNameBuilder;

import com.example.directory.domain.CreatePersonCommand;
import com.example.directory.ldap.PersonEntry;

public final class PersonWriteMapper {

    private PersonWriteMapper() {
    }

    public static PersonEntry toEntry(CreatePersonCommand command) {
        PersonEntry entry = new PersonEntry();

        Name dn = LdapNameBuilder.newInstance("ou=people")
            .add("uid", command.uid())
            .build();

        entry.setDn(dn);
        entry.setUid(command.uid());
        entry.setCommonName(command.commonName());
        entry.setSurname(command.surname());
        entry.setEmail(command.email());

        return entry;
    }
}
```

Write service:

```java
import org.springframework.ldap.core.LdapOperations;
import org.springframework.stereotype.Service;

@Service
public class PersonWriteService {

    private final LdapOperations ldap;

    public PersonWriteService(LdapOperations ldap) {
        this.ldap = ldap;
    }

    public void create(CreatePersonCommand command) {
        validate(command);
        PersonEntry entry = PersonWriteMapper.toEntry(command);
        ldap.create(entry);
    }

    private static void validate(CreatePersonCommand command) {
        if (command.uid() == null || command.uid().isBlank()) {
            throw new IllegalArgumentException("uid is required");
        }
        if (command.commonName() == null || command.commonName().isBlank()) {
            throw new IllegalArgumentException("commonName is required");
        }
        if (command.surname() == null || command.surname().isBlank()) {
            throw new IllegalArgumentException("surname is required");
        }
    }
}
```

`LdapNameBuilder` constructs DNs using RDN structure; never concatenate DN strings with commas. The example above assumes `ContextSource`'s base is compatible with the relative DN `ou=people,uid=...` and that the schema permits the entry.

When all `@DnAttribute(index = ...)` annotations are configured, ODM can compute the DN from RDN fields. When DN components are not fully configured or you want exact control over the naming context, assigning `Name` to `@Id` as shown is clearer.

### Note on updates

If a DN-participating field changes, it may trigger an entry rename/move operation rather than just an attribute update. Check `@DnAttribute`, current DN, and target DN; test against a test directory before writing to production.

If a non-DN field such as `mail` changes, the DN remains unchanged. Do not use email as the DN merely to simplify the mapper.

## 10. Optional Attributes, Collections, and Conversion

### 10.1. Attributes can be absent

Not every LDAP attribute exists on every entry. For example, `mail` may be optional:

```java
@Attribute(name = "mail")
private String email;
```

The mapper can leave the field `null` if the attribute does not exist or is not returned. Therefore:

- Do not call `email.toLowerCase()` without a null check.
- Distinguish optional attributes from business-required attributes.
- Validate after materialization if mandatory data must be guaranteed.
- Do not fabricate default values and write them back to LDAP without an explicit policy.

### 10.2. Multi-valued attributes

LDAP allows attributes to hold multiple values. For example, `telephoneNumber`, `memberOf`, or `uniqueMember` can be represented by Java collections when compatible with schema/server and mapping types.

```java
@Attribute(name = "telephoneNumber")
private List<String> telephoneNumbers = new ArrayList<>();
```

Do not declare `String` for an attribute that can hold multiple values and assume there is only one. Verify collection types and converters with your Spring LDAP version.

### 10.3. Binary and specialized Java types

Some attributes are binary, such as photos/certificates or byte identifiers. Do not force all LDAP values into `String`. `@Attribute` supports mapping/syntax declarations; `ObjectDirectoryMapper` also supports `ConversionService` for registering custom converters.

With Spring Boot, custom `Converter` beans can be picked up by Boot's ODM configuration. When configuring `LdapTemplate` manually, provide an `ObjectDirectoryMapper` configured with `ConversionService`.

Conceptual example:

```java
@Component
public class DirectoryStatusConverter
        implements Converter<String, AccountStatus> {

    @Override
    public AccountStatus convert(String source) {
        return switch (source) {
            case "active" -> AccountStatus.ACTIVE;
            case "disabled" -> AccountStatus.DISABLED;
            default -> AccountStatus.UNKNOWN;
        };
    }
}
```

`AccountStatus` is an application enum. When using bidirectional converters to write to LDAP, define the reverse converter and handle unrecognized values. Do not assume a read converter alone suffices for create/update.

## 11. Constructors Are Not the Only Place to Enforce Invariants

With immutable domain objects, constructors can enforce invariants because all fields are passed together:

```java
public record Person(
    String uid,
    String commonName,
    String email
) {
    public Person {
        if (uid == null || uid.isBlank()) {
            throw new IllegalArgumentException("uid is required");
        }
        if (commonName == null || commonName.isBlank()) {
            throw new IllegalArgumentException("commonName is required");
        }
    }
}
```

However, ODM entities are populated after the constructor executes. Therefore, never assume `PersonEntry`'s constructor sees complete LDAP data.

You can add a post-mapping validation step:

```java
public final class PersonEntryValidator {

    private PersonEntryValidator() {
    }

    public static void validate(PersonEntry entry) {
        if (entry.getDn() == null) {
            throw new IllegalStateException("DN is missing");
        }
        if (entry.getUid() == null || entry.getUid().isBlank()) {
            throw new IllegalStateException("uid is missing");
        }
        if (entry.getCommonName() == null
                || entry.getCommonName().isBlank()) {
            throw new IllegalStateException("cn is missing");
        }
    }
}
```

Then convert to the domain record:

```java
PersonEntry entry = ldap.findByDn(dn, PersonEntry.class);
PersonEntryValidator.validate(entry);
Person person = PersonMapper.toDomain(entry);
```

This helps distinguish mapping/schema errors from business invariant errors.

## 12. Repositories and ODM: Annotations Must Use the Right Namespace

Repository example:

```java
import java.util.List;

import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository
        extends LdapRepository<PersonEntry> {

    List<PersonEntry> findBySurname(String surname);
}
```

The `PersonEntry` entity must use Spring LDAP ODM annotations:

- `org.springframework.ldap.odm.annotations.Entry`;
- `org.springframework.ldap.odm.annotations.Id`;
- `org.springframework.ldap.odm.annotations.Attribute`;
- `org.springframework.ldap.odm.annotations.DnAttribute`;
- `org.springframework.ldap.odm.annotations.Transient`.

Do not replace `@Id` with the identically named `org.springframework.data.annotation.Id`. Spring Data LDAP repositories use Spring LDAP's mapping layer and require an ID of type `javax.naming.Name`.

Repositories reduce boilerplate for CRUD/queries, but do not change ODM entity instantiation limits. If `PersonEntry` lacks a suitable constructor/field model, calling the repository will hit the same mapping issues as `LdapTemplate.find()`.

Per Spring Data LDAP documentation, paging and sorting are not supported in the conventional repository manner due to LDAP protocol specifics.

## 13. Common Errors

| Symptom | Cause | How to Handle |
| --- | --- | --- |
| ODM reports missing zero-argument constructor | Class only has parameterized constructors or a non-public constructor | Add a public no-arg constructor to the ODM entity |
| Cannot instantiate Java record | Records lack no-arg constructors; components are `final` | Use a mutable ODM entity or map directly to the record |
| `final` field is never populated | ODM must assign fields after constructor execution | Use non-`final` fields in ODM entities |
| Internal field gets written to LDAP | All regular fields map by name by default | Mark with `@Transient` |
| DN is not computed properly | `@DnAttribute` missing `index` or wrong `index` | Check RDN/base order and supply `Name` explicitly |
| `@DnAttribute` fails to map `UUID` | Annotation only supports `String` | Extract DN value as `String` then convert in mapper/domain |
| Creating entry fails with schema violation | `objectClasses` or mandatory attributes mismatch schema | Check schema/LDIF and `@Entry` |
| Multi-valued attribute loses values | Used scalar type or wrong converter | Use an appropriate collection and test multiple values |
| Repository rejects ID | Wrongly used Spring Data `@Id` or non-`Name` ID field | Use ODM `@Id` and `javax.naming.Name` |
| Constructor sets default but field changes afterward | ODM populates fields after constructor | Do not rely solely on ODM constructors for final invariants |
| Domain object mutated unexpectedly | Returned mutable ODM entity outside the service | Map to an immutable domain record |

## 14. Testing Constructors and Mappings

Have unit tests checking entity structure before connecting to a directory.

### 14.1. Checking the no-argument constructor

```java
import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;
import static org.junit.jupiter.api.Assertions.assertNotNull;

import org.junit.jupiter.api.Test;

class PersonEntryConstructionTest {

    @Test
    void hasPublicNoArgumentConstructor() throws Exception {
        var constructor = PersonEntry.class.getConstructor();

        assertNotNull(constructor);
        assertDoesNotThrow(constructor::newInstance);
    }
}
```

This test checks class shape. It does not prove schema or LDAP mapping works.

### 14.2. Testing the mapper to an immutable domain model

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import javax.naming.ldap.LdapName;

import org.junit.jupiter.api.Test;

class PersonMapperTest {

    @Test
    void mapsMutableEntryToImmutablePerson() throws Exception {
        PersonEntry entry = new PersonEntry();
        entry.setDn(new LdapName(
            "uid=linh,ou=people,dc=example,dc=org"));
        entry.setUid("linh");
        entry.setCommonName("Linh Nguyen");
        entry.setSurname("Nguyen");
        entry.setEmail("linh@example.org");
        entry.setTelephoneNumbers(List.of("+84-28-5550-1001"));

        Person person = PersonMapper.toDomain(entry);

        assertEquals("linh", person.uid());
        assertEquals("Linh Nguyen", person.commonName());
        assertEquals(1, person.telephoneNumbers().size());
    }
}
```

### 14.3. Integration tests with LDAP

On an embedded LDAP server or test directory, verify:

1. `findByDn` materializes the entity accurately;
2. `findOne` and `find` map `@Entry`/`@Attribute` properly;
3. DN is assigned to the `@Id` field;
4. `@DnAttribute` reads the RDN accurately;
5. Missing optional attributes do not crash the mapper unexpectedly;
6. Multi-valued attributes map all values;
7. `create` uses schema-compliant object classes and attributes;
8. `update` modifies attributes accurately;
9. `delete` removes only fixtures in the test directory;
10. Entities lacking a public no-arg constructor are rejected;
11. Entities using `final`/constructor-only fields are not treated as supported ODM models;
12. Immutable records still work when mapped via a custom `ContextMapper`.

### Test matrix

| Test | Data/Scenario | Expectation |
| --- | --- | --- |
| **T1** | Entity with public no-arg constructor | ODM manages the class |
| **T2** | Entity with parameterized constructor only | ODM reports instantiation/metadata error |
| **T3** | Entity is a record | Not directly usable with default ODM |
| **T4** | Valid `@Id Name` | DN mapped accurately |
| **T5** | `@Id String` | Metadata validation fails |
| **T6** | `@Transient` on internal field | Field is not written as an LDAP attribute |
| **T7** | `@DnAttribute` with `String` | RDN mapped to field |
| **T8** | `@DnAttribute` with non-`String` type | Metadata validation fails |
| **T9** | Optional attribute absent | Field stays absent/null per mapping |
| **T10** | Multi-valued attribute | Collection receives all values |
| **T11** | Schema missing object class | Create/update rejected by directory |
| **T12** | Mapper to domain record | Domain object created via constructor |
| **T13** | Repository using wrong `@Id` namespace | Repository mapping fails to work properly |
| **T14** | Bidirectional custom converter | Read/write converts types accurately |
| **T15** | DN field changes | Check rename/move semantics, not just attribute modify |

## 15. Guide to Choosing a Model by Use Case

| Use Case | Appropriate Design |
| --- | --- |
| Small application, simple LDAP CRUD | Mutable ODM entity with public no-arg constructor |
| Domain requires strict immutability | ODM entity in adapter, immutable domain model in application layer |
| Read-only and want to return records | `ContextMapper`/`AttributesMapper` calling constructor directly |
| Need to map specialized attribute types | ODM `ConversionService`/custom converters or custom mapper |
| Need complex DN logic | Construct `Name` with `LdapNameBuilder`, verify `@DnAttribute` and rename behavior |
| Entity has rich business invariants | Validate after ODM mapping then construct domain object |
| Spring Data LDAP repository | Entity using proper ODM annotations and `Name` ID type |

There is no requirement to use ODM for every query. `LdapTemplate.search` with a custom mapper is the right choice when LDAP entities should not become domain models.

## 16. Entity Design Checklist

- [ ] Entity has `@Entry` and declares schema-compliant object classes.
- [ ] `@Id` field uses `javax.naming.Name`.
- [ ] Default ODM entity has a public no-argument constructor.
- [ ] Fields populated by the mapper are not declared `final`.
- [ ] Non-LDAP fields are marked `@Transient`.
- [ ] `@Attribute` specifies the LDAP name when it differs from the Java name.
- [ ] `@DnAttribute` is used only on `String` fields.
- [ ] Understand `@DnAttribute` also maps as an LDAP attribute unless `@Transient` is added.
- [ ] Multi-valued attributes use compatible collections and converters.
- [ ] Optional attributes handle `null`.
- [ ] Business invariants are validated after ODM materialization.
- [ ] Mutable entities do not leak across domain/API boundaries.
- [ ] Immutable records are constructed via dedicated mappers/constructors.
- [ ] Repositories use Spring LDAP ODM annotations, not Spring Data `@Id`.
- [ ] Integration tests cover constructors, DNs, schemas, conversions, and CRUD.

## 17. Self-Assessment Questions

**Question 1.** Why is a Java record not a direct ODM entity suitable for default Spring LDAP ODM?  
**Answer:** Records only have a canonical constructor and `final` components; default ODM instantiates via a public no-argument constructor and populates fields afterward.

**Question 2.** Which type should a Spring LDAP ODM `@Id` field use?  
**Answer:** `javax.naming.Name`, because the ID represents a structured DN.

**Question 3.** Does `@DnAttribute` support `UUID` fields directly?  
**Answer:** No. `@DnAttribute` fields only support `String`; conversion can happen later in the mapper/domain layer.

**Question 4.** Does `@DnAttribute` automatically prevent a field from being written as an LDAP attribute?  
**Answer:** No. The field is still mapped by field name unless also annotated with `@Transient`.

**Question 5.** Should final invariants be placed inside an ODM entity's constructor?  
**Answer:** Do not rely on that, because ODM populates fields after the constructor runs. Validate after mapping and then construct the domain object.

**Question 6.** To keep the domain immutable while still using Spring Data LDAP repositories, what should you do?  
**Answer:** Use a mutable ODM entity as the adapter/repository type, then convert to an immutable domain model at the service boundary.

**Question 7.** What does `@Transient` do?  
**Answer:** Excludes the field from LDAP persistence mapping, making it suitable for computed/internal state.

**Question 8.** If you only need to read LDAP into a record, is ODM mandatory?  
**Answer:** No. You can use `ContextMapper` or `AttributesMapper` and invoke the record's constructor yourself.

## References

- [Spring LDAP — Object-Directory Mapping](https://docs.spring.io/spring-ldap/reference/odm.html)
- [Spring LDAP — ObjectDirectoryMapper API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/odm/core/ObjectDirectoryMapper.html)
- [Spring LDAP — DefaultObjectDirectoryMapper API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/odm/core/impl/DefaultObjectDirectoryMapper.html)
- [Spring LDAP — LdapOperations API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapOperations.html)
- [Spring Data LDAP — Repository Configuration](https://docs.spring.io/spring-data/ldap/reference/ldap/configuration.html)
- [Spring Data — Object Mapping Fundamentals](https://docs.spring.io/spring-data/ldap/reference/data-commons/4.2/object-mapping.html)
- [RFC 4512 — LDAP Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512.html)
- [RFC 4514 — LDAP Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514.html)
