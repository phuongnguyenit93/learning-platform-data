# Ignoring Non-Persisted Fields with `@Transient`

In **Spring Data LDAP**, an ODM entity typically represents an LDAP entry. By default, entity fields are mapped to LDAP attributes using the field name; annotations such as `@Id`, `@Attribute`, and `@DnAttribute` adjust that mapping. However, not all data inside a Java object belongs in the directory.

An entity may need additional fields for UI presentation or in-application processing, such as:

- `displayLabel` assembled from full name and employee ID.
- `selected` indicating whether a row is currently selected on screen.
- `searchScore` holding the ranking score of a search result.
- `localNote` serving as a note used only in an internal workflow.
- `department` extracted from an OU component of the DN without needing to be stored again as an LDAP attribute.

If these fields are left in the default mapping, ODM may attempt to read or write them as LDAP entry attributes. That can trigger schema errors, bloat directory data, or accidentally store UI state into a shared data source.

Spring LDAP ODM provides the **`org.springframework.ldap.odm.annotations.Transient`** annotation to mark fields excluded from LDAP mapping. The field remains part of the Java object, while the Object Directory Mapper skips that field when mapping entries.

After this lesson, you will be able to:

- Explain why ODM maps fields by name by default.
- Properly use `org.springframework.ldap.odm.annotations.Transient`.
- Distinguish Spring LDAP `@Transient` from Java `transient`, JPA `@Transient`, and Jackson `@JsonIgnore`.
- Use `@Transient` for derived fields, temporary state, and application-only fields.
- Combine `@DnAttribute` with `@Transient` when you only want to extract a value from the DN.
- Understand effects on create, find, and update in `LdapTemplate`/repositories.
- Write tests ensuring the field does not appear on LDAP entries.

## 1. How Does ODM Map Fields?

Spring LDAP Object-Directory Mapping (ODM) maps Java objects to LDAP entries. A managed entity needs `@Entry` at the class level and `@Id` for the DN. The remaining fields are mapped to LDAP attributes by field name by default.

Example:

```java
@Entry(
    objectClasses = {
        "top",
        "person",
        "organizationalPerson",
        "inetOrgPerson"
    },
    base = "ou=people"
)
public class PersonEntry {

    @Id
    private Name dn;

    private String uid;
    private String cn;
    private String sn;
    private String mail;
}
```

The fields `uid`, `cn`, `sn`, and `mail` are mapped by their corresponding names. `@Attribute` is not required when the Java field name matches the LDAP attribute name.

When the field name and attribute name differ, use `@Attribute`:

```java
@Attribute(name = "cn")
private String commonName;
```

When a field represents a component in the DN, use `@DnAttribute`:

```java
@DnAttribute("uid")
private String username;
```

ODM has a broad default mapping rule: **any field not excluded will be treated as LDAP data**. An application-only field must be marked explicitly.

## 2. Spring LDAP ODM's `@Transient`

Annotation to import:

```java
import org.springframework.ldap.odm.annotations.Transient;
```

Characteristics of the annotation in Spring LDAP:

| Property | Value |
| --- | --- |
| Package | `org.springframework.ldap.odm.annotations` |
| Target | `FIELD` |
| Retention | `RUNTIME` |
| Purpose | Marks a field in an `@Entry` class not to be persisted/mapped as an LDAP attribute |
| Applicable Component | Spring LDAP ODM / `OdmManager` |

Example:

```java
@Transient
private String displayLabel;
```

The `displayLabel` field:

- Still exists on the Java object.
- Can be assigned or computed by the application.
- Is not mapped by ODM to an LDAP attribute.
- Is not populated by ODM from an LDAP attribute when materializing the entity.
- Is not written by ODM to LDAP when creating or updating the entity.

**`@Transient` does not remove the field from the class.** It only controls Spring LDAP ODM mapping. If the application serializes the object, produces JSON, logs it, or puts it into a cache, the field can still appear depending on how those layers handle it.

### 2.1. Difference from default field mapping

Without `@Transient`:

```java
private String displayLabel;
```

ODM treats this field as an LDAP attribute named `displayLabel`.

With `@Transient`:

```java
@Transient
private String displayLabel;
```

ODM ignores this field. If the directory schema does not define `displayLabel`, attempting to write an unexcluded field can cause schema errors or server failures when processing the entry.

### 2.2. Complete entity example

```java
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;
import org.springframework.ldap.odm.annotations.Transient;

@Entry(
    objectClasses = {
        "top",
        "person",
        "organizationalPerson",
        "inetOrgPerson"
    },
    base = "ou=people"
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

    @Transient
    private String displayLabel;

    @Transient
    private boolean selected;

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

    public String getCommonName() {
        return commonName;
    }

    public void setCommonName(String commonName) {
        this.commonName = commonName;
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

    public String getDisplayLabel() {
        return displayLabel;
    }

    public void setDisplayLabel(String displayLabel) {
        this.displayLabel = displayLabel;
    }

    public boolean isSelected() {
        return selected;
    }

    public void setSelected(boolean selected) {
        this.selected = selected;
    }
}
```

In this example, `uid`, `cn`, `sn`, and `mail` are directory data. `displayLabel` and `selected` are purely application state.

## 3. Derived Fields and Temporary State

`@Transient` is especially useful for fields that can be recomputed from persisted data.

### 3.1. Derived fields

Example of a display label built from name and UID:

```java
@Transient
private String displayLabel;

public void rebuildDisplayLabel() {
    if (commonName == null || commonName.isBlank()) {
        displayLabel = uid;
        return;
    }

    displayLabel = commonName + " [" + uid + "]";
}
```

The `displayLabel` value does not need to be stored in LDAP because it can be recomputed from `commonName` and `uid`. Benefits:

- Avoids duplicating data in the directory.
- Avoids updating multiple attributes when name or UID changes.
- Avoids adding LDAP schema attributes solely for UI needs.
- Display rules can change without directory migrations.

When reading an entity, the application calls the computation method after ODM has populated persistent fields:

```java
PersonEntry person = ldapTemplate.findOne(
        query,
        PersonEntry.class);

if (person != null) {
    person.rebuildDisplayLabel();
}
```

ODM does not call `rebuildDisplayLabel()` automatically. If the derived value must always be present, invoke it in a service/factory or build a response DTO.

### 3.2. UI state

Example:

```java
@Transient
private boolean selected;

@Transient
private int searchScore;

@Transient
private String highlightText;
```

These fields are only meaningful during a single search or screen interaction. You should not store `selected` or `searchScore` in LDAP since they are not durable user attributes.

### 3.3. Cacheable computed data

An entity can hold computed values:

```java
@Transient
private List<String> validationMessages;
```

The application may populate the message list after validating data. When loading a fresh entity from LDAP, ODM does not restore this list. If it needs to be displayed again, re-run validation or construct a response from persistent data.

Do not confuse in-object caching with persistent caching. If data must persist across processes or restarts, use a proper cache store instead of expecting `@Transient` to retain values.

## 4. Effects on Create, Read, and Update

`@Transient` takes effect throughout the ODM mapping workflow, not only during writes.

| Operation | `@Transient` Field |
| --- | --- |
| Create | Not written as an LDAP attribute |
| Find/lookup via ODM | Not populated from an LDAP attribute |
| Update | Not used by ODM to generate LDAP attribute modifications |
| Delete | Does not affect DN resolution or entry deletion |

### 4.1. Creating an entity

Suppose the application creates:

```java
PersonEntry person = new PersonEntry();
// Assume DN has been set to a valid javax.naming.Name for the entry.
person.setUid("lan");
person.setCommonName("Nguyen Thi Lan");
person.setSurname("Nguyen");
person.setEmail("lan@example.org");
person.setDisplayLabel("Nguyen Thi Lan [lan]");

ldapTemplate.create(person);
```

The LDAP entry receives only ODM-mapped fields. `displayLabel` is not written as an attribute.

### 4.2. Reading the entity back

After reading the entry via ODM:

```java
PersonEntry loaded = ldapTemplate.findOne(
        LdapQueryBuilder.query()
                .where("uid").is("lan"),
        PersonEntry.class);
```

ODM loads `uid`, `cn`, `sn`, and `mail` per the mapping. The `displayLabel` field is not fetched from LDAP. Its value depends on the constructor/field initialization and application logic; it is not restored from the directory.

If the label needs to be displayed:

```java
if (loaded != null) {
    loaded.rebuildDisplayLabel();
}
```

### 4.3. Updating an entity

```java
loaded.setCommonName("Nguyen Lan");
loaded.setDisplayLabel("Lan Nguyen [lan]");

ldapTemplate.update(loaded);
```

ODM updates persistent fields per the mapping. The `displayLabel` value does not become an LDAP modification.

**Note:** If the LDAP entry already contains an attribute matching the `@Transient` field name, the annotation is not a command to delete that attribute. ODM simply ignores the field; removing an existing attribute must be done via an explicit LDAP operation or data migration.

### 4.4. `@Transient` is not an attribute-deletion command

Suppose an entry currently has:

```ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Nguyen Thi Lan
sn: Nguyen
description: Old directory note
```

If the `description` field on the entity is marked `@Transient`, ODM will not map that value onto the object. Adding the annotation does not delete `description: Old directory note` from LDAP.

If business logic requires deleting the attribute, use an explicit modification:

```java
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

ModificationItem removeDescription = new ModificationItem(
        DirContext.REMOVE_ATTRIBUTE,
        new BasicAttribute("description"));

ldapTemplate.modifyAttributes(
        person.getDn(),
        new ModificationItem[] {removeDescription});
```

Only execute the deletion after verifying the DN, attribute, and permissions. `@Transient` only controls ODM mapping; it does not replace explicit attribute CRUD.

## 5. Combining `@DnAttribute` and `@Transient`

This is an important case in Spring LDAP ODM.

`@DnAttribute` extracts a value from a DN component. However, **`@DnAttribute` does not automatically exclude the field from attribute mapping**. Spring LDAP documentation states clearly that a field with `@DnAttribute` is still mapped as an LDAP attribute unless also annotated with `@Transient`.

### 5.1. When only the value from the DN is needed

Example DN:

```text
uid=lan,ou=engineering,ou=people,dc=example,dc=org
```

Entity:

```java
@DnAttribute(value = "ou", index = 0)
@Transient
private String department;
```

Meaning:

- `@DnAttribute` extracts the `ou=engineering` component from the DN at the declared index.
- `@Transient` prevents the `department` field from also being mapped as an LDAP attribute.

If `@Transient` is omitted, the field can both be extracted from the DN and participate in attribute mapping under the Java field name. That is not always desirable.

### 5.2. When both the DN component and an LDAP attribute are desired

If business logic genuinely needs both the DN component value and a corresponding LDAP attribute, you can use `@DnAttribute` with `@Attribute` in a suitable design, without `@Transient`:

```java
@Attribute(name = "ou")
@DnAttribute(value = "ou", index = 0)
private String department;
```

In this case, the field is used for both DN mapping and LDAP attribute mapping. Ensure schema, naming rules, and data remain consistent.

### 5.3. Choosing the right semantics

| Requirement | Annotation |
| --- | --- |
| Read value from an LDAP attribute | `@Attribute` or default mapping |
| Read value from a DN component | `@DnAttribute` |
| Read from DN without storing as an LDAP attribute | `@DnAttribute` + `@Transient` |
| Application-only use | `@Transient` |
| Both read from DN and map as an LDAP attribute | `@DnAttribute` + `@Attribute` (without `@Transient`) |

Do not add `@Transient` if the field genuinely needs to be stored in the directory. The annotation will cause ODM to skip the mapping you expect.

## 6. Distinguishing Similarly Named Annotations

In the Java/Spring ecosystem, multiple mechanisms share the name "transient". Choosing the wrong import can prevent LDAP mapping from working as expected.

| Mechanism | Package/Syntax | Purpose |
| --- | --- | --- |
| Spring LDAP ODM | `org.springframework.ldap.odm.annotations.Transient` | Excludes field from Spring LDAP ODM mapping |
| Java Serialization | `transient` keyword | Excludes field from default Java Object Serialization |
| JPA | `jakarta.persistence.Transient` | Excludes property from JPA persistence mapping |
| Spring Data Commons | `org.springframework.data.annotation.Transient` | Excludes property from the corresponding Spring Data framework mapping |
| Jackson | `@JsonIgnore` | Excludes property from JSON serialization/deserialization per Jackson configuration |

### 6.1. Use the right import for Spring LDAP ODM

Right:

```java
import org.springframework.ldap.odm.annotations.Transient;
```

Do not substitute:

```java
import jakarta.persistence.Transient;
import org.springframework.data.annotation.Transient;
```

Spring LDAP repositories require entities annotated with Spring LDAP's ODM annotation suite. Using a similarly named annotation from another framework is not an equivalent substitute for ODM.

### 6.2. Java `transient` keyword does not replace the ODM annotation

Example:

```java
private transient String displayLabel;
```

The Java `transient` keyword belongs to Java Serialization. It does not clearly express Spring LDAP ODM mapping rules. To exclude a field from ODM, use:

```java
@Transient
private String displayLabel;
```

If an application simultaneously needs to exclude a field from Java Serialization and LDAP ODM, both the Java modifier and the ODM annotation can be used, but the two mechanisms solve different problems. Adding only the Java modifier does not replace the Spring LDAP annotation.

### 6.3. `@Transient` does not replace `@JsonIgnore`

A field skipped by ODM can still be serialized by Jackson if it has a getter and is configured to be included in JSON:

```java
@Transient
private String internalCalculation;

public String getInternalCalculation() {
    return internalCalculation;
}
```

If the API must not return this field, design a response DTO or configure JSON explicitly, such as `@JsonIgnore` where appropriate. **Do not use persistence annotations as a substitute for API data controls.**

### 6.4. `@Transient` is not an LDAP security control

The annotation does not:

- Create or modify LDAP ACLs.
- Prevent a service account from reading an attribute via manual JNDI queries.
- Encrypt values in the directory.
- Hide fields from logs, debuggers, or JSON.
- Delete existing attributes in the directory.

If a field contains sensitive data, enforce LDAP permissions, query projections, DTOs, logging rules, and caching controls at their respective layers.

## 7. Scope of `@Transient`

`@Transient` applies to mapping performed by Spring LDAP ODM. Do not extend the annotation's semantics to every LDAP API.

| Access Method | Controlled by `@Transient`? |
| --- | --- |
| `LdapTemplate.findOne(query, Entity.class)` | Yes, when using ODM mapping |
| `LdapTemplate.find(query, Entity.class)` | Yes |
| `LdapTemplate.findByDn(dn, Entity.class)` | Yes |
| `LdapTemplate.create(entity)` | Yes |
| `LdapTemplate.update(entity)` | Yes |
| Spring LDAP repository with ODM entity | Yes, through ODM |
| `LdapTemplate.search(query, AttributesMapper)` | Not automatically; mapper is defined by application |
| JNDI `DirContext.getAttributes(...)` | No |
| `LdapTemplate.modifyAttributes(...)` | Not automatically |
| Jackson JSON serialization | No |
| Java Serialization | No |

### 7.1. `AttributesMapper` can still read the attribute

If you need to read an LDAP attribute with a manual query, you can still use `AttributesMapper`:

```java
String description = ldapTemplate.lookup(
        personDn,
        attrs -> {
            var attribute = attrs.get("description");
            if (attribute == null) {
                return null;
            }
            return (String) attribute.get();
        });
```

The `description` field on an ODM entity might be marked `@Transient`, yet the manual query above still reads the `description` attribute if the directory returns it and the caller has permission. Those are two separate mapping paths.

### 7.2. Query projection is a separate concern

`@Transient` does not necessarily stop the LDAP server from sending the attribute. If a query requests all attributes, the server may still return the attribute, which ODM then ignores.

If the goal is to reduce network payload, specify returned attributes in search controls/query projections, such as `SearchControls.setReturningAttributes(...)`. If the goal is to restrict read access, configure directory ACLs.

Three distinct mechanisms:

- `@Transient`: Java field excluded from ODM mapping.
- Returning attributes: client asks the server for a specific attribute subset.
- LDAP ACLs: server controls which principal may read which attributes.

## 8. Constructors, Default Values, and Field Lifecycle

Because ODM ignores transient fields, it does not populate them from LDAP. Their actual runtime values depend on how the object is constructed:

- Primitive fields have Java default values if uninitialized.
- Reference fields may be `null` if uninitialized.
- Constructors or field initializers can assign local values.
- Application logic can assign values after ODM completes mapping.

Do not assume ODM automatically recomputes derived fields or invokes a JPA lifecycle callback.

### 8.1. Field with an initializer

```java
@Transient
private List<String> warnings = new ArrayList<>();
```

ODM does not load `warnings` from LDAP. An object instantiated by a constructor initializing the field can retain an empty list; the application adds warnings afterward.

### 8.2. Parameterized constructors

When designing entities with constructors, ensure constructors and instantiation align with the ODM mechanism of your Spring LDAP version. Transient fields have no directory values to restore. Never design a constructor that requires a transient field to be populated from LDAP.

For example, if `displayLabel` should be computed from `commonName`:

```java
public void rebuildDisplayLabel() {
    this.displayLabel =
            commonName == null ? uid : commonName + " [" + uid + "]";
}
```

Call this method after the object is loaded or constructed from persistent data. Do not expect ODM to call it automatically.

### 8.3. Do not use `@Transient` to hide a mapping error

If a field genuinely needs to be saved and the schema reports an error, marking it transient merely masks the symptom and drops persisted data. Check:

- Attribute name and spelling.
- Whether the schema defines the attribute.
- Whether the entry's `objectClass` permits the attribute.
- Whether syntax, cardinality, and converters are compatible.
- Whether the service account has write permission for the attribute.

Only use `@Transient` when the field truly sits outside the LDAP data model.

## 9. Combining with Spring LDAP Repositories

Spring LDAP repositories work with entities annotated using Spring LDAP ODM. Example:

```java
import java.util.Optional;
import javax.naming.Name;
import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository
        extends LdapRepository<PersonEntry> {

    Optional<PersonEntry> findByUid(String uid);
}
```

The `PersonEntry` entity can contain `@Transient` fields. When the repository materializes the entity, ODM applies entity metadata and skips transient fields.

Service example:

```java
@Service
public class PersonDirectoryService {

    private final PersonRepository repository;

    public PersonDirectoryService(PersonRepository repository) {
        this.repository = repository;
    }

    public Optional<PersonEntry> findPerson(String uid) {
        return repository.findByUid(uid)
                .map(person -> {
                    person.rebuildDisplayLabel();
                    return person;
                });
    }
}
```

The `displayLabel` field is computed in the service after the repository returns the entity. It is not saved back when calling repository save/update.

**Note:** `@Transient` does not turn a field into a queryable repository property. If you need to search by an LDAP attribute, that attribute must actually exist and be supported by queries/filters. A transient field is purely Java state.

## 10. When to Use and When Not to Use

| Case | Should You Use It? | Reason |
| --- | --- | --- |
| Display label computed from CN and UID | Yes | Can be recomputed |
| Row selection flag in UI | Yes | UI-only state |
| Search ranking score | Yes | Not directory data |
| Cached validation messages | Yes | Can be recomputed |
| Value extracted from DN without needing a separate attribute | Yes, combined with `@DnAttribute` | Avoids duplicate attribute mapping |
| User's primary email | No | Data that must be persisted in the directory |
| Contact phone number | No if business logic requires persistence | Annotation removes field from mapping |
| Group membership used for authorization | No | Must not be omitted from data model if read/write is needed |
| Employee ID synced across systems | No | Needs to be stored or managed in an appropriate data source |
| Password/hash stored in directory | Do not use `@Transient` for protection | Requires ACLs and secure authentication flows |

### 10.1. When data is only for API responses

If the goal is a response differing from the persistence entity, creating a DTO is usually preferable:

```java
public record PersonResponse(
        String uid,
        String displayName,
        String email,
        boolean selected) {
}
```

Service maps entity to DTO:

```java
PersonResponse toResponse(PersonEntry person, boolean selected) {
    String displayName = person.getCommonName() == null
            ? person.getUid()
            : person.getCommonName();

    return new PersonResponse(
            person.getUid(),
            displayName,
            person.getEmail(),
            selected);
}
```

DTOs decouple API contracts from the LDAP model. `@Transient` remains helpful for internal entity fields, though ODM entities should not be used as default API response models.

## 11. Testing `@Transient`

A unit test checking annotations can verify declared metadata, while an integration test proves the field is actually not written/read through ODM.

### 11.1. Field-level annotation check

```java
import java.lang.reflect.Field;
import org.springframework.ldap.odm.annotations.Transient;

Field field = PersonEntry.class.getDeclaredField("displayLabel");

if (!field.isAnnotationPresent(Transient.class)) {
    throw new AssertionError(
            "displayLabel must be excluded from ODM mapping");
}
```

This checks class structure, not whether the directory server receives the attribute.

### 11.2. Integration test verifying create does not write transient fields

Prepare entity:

```java
PersonEntry person = new PersonEntry();
person.setUid("lan");
person.setCommonName("Nguyen Thi Lan");
person.setSurname("Nguyen");
person.setEmail("lan@example.org");
person.setDisplayLabel("Nguyen Thi Lan [lan]");

ldapTemplate.create(person);
```

Then read the LDAP attribute directly to verify `displayLabel` does not exist:

```java
Boolean hasDisplayLabel = ldapTemplate.lookup(
        person.getDn(),
        attrs -> attrs.get("displayLabel") != null);

if (Boolean.TRUE.equals(hasDisplayLabel)) {
    throw new AssertionError(
            "Transient field was persisted to LDAP");
}
```

The test must run against a test directory with the corresponding schema and `objectClass`. Even if the attribute is disallowed by the schema, checking remains useful—just ensure the test confirms the right reason the field was not written, not merely server rejection of the attribute.

### 11.3. Integration test verifying read does not load transient fields

Seed an entry with a schema-supported attribute whose corresponding Java field is marked transient:

```ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Nguyen Thi Lan
sn: Nguyen
mail: lan@example.org
description: Directory-only value
```

Entity:

```java
@Transient
private String description;
```

When finding the entry via ODM, the `description` field is not populated from LDAP. To verify the attribute still exists in the directory, use a separate `AttributesMapper` or a direct lookup.

### 11.4. Integration test verifying update does not write transient fields

1. Create or read an entry.
2. Assign a new value to the transient field.
3. Update the entity via ODM.
4. Read the attribute directly in LDAP.
5. Verify the transient field generated no LDAP modification.

If the attribute already existed beforehand, verify the annotation did not automatically delete it. Deletion requires a separate test for `modifyAttributes(REMOVE_ATTRIBUTE)`.

### 11.5. Verifying `@DnAttribute` combined with `@Transient`

Prepare a DN with an OU component:

```text
uid=lan,ou=engineering,ou=people,dc=example,dc=org
```

Entity:

```java
@DnAttribute(value = "ou", index = 0)
@Transient
private String department;
```

Verify:

- The `department` value is extracted from the `ou=engineering` component per index 0 configuration in the DN relative to base `ou=people`.
- No separate LDAP attribute is created for the `department` field.
- Updating the entity does not write a `department` attribute simply because this field holds a value.

### 11.6. Test matrix

| Test Case | Expectation |
| --- | --- |
| Persistent field without `@Transient` | ODM maps by field name |
| `@Transient` field on create | Does not create corresponding LDAP attribute |
| `@Transient` field on find | Does not load value from LDAP attribute |
| `@Transient` field on update | Does not create modification from field |
| Old attribute already exists | Annotation does not delete attribute automatically |
| `@DnAttribute` + `@Transient` | Reads DN component without mapping an extra LDAP attribute |
| Wrong annotation package used | Test detects field is not excluded by ODM as intended |
| JSON serializing the entity | Field can still appear without DTO/JSON rules |
| Querying with `AttributesMapper` | Can read attribute independently of ODM annotations |

## 12. Common Errors

| Symptom | Cause | How to Handle |
| --- | --- | --- |
| Entry creation fails schema due to auxiliary field | Field was not excluded from default mapping | Add Spring LDAP `@Transient` |
| Transient field is always null after find | ODM does not populate that field | Recompute in service or DTO |
| Used Java `transient` yet ODM still maps field | Confused Java Serialization with ODM | Use the proper annotation package |
| Imported `jakarta.persistence.Transient` yet ODM still writes | Used JPA annotation instead of Spring LDAP annotation | Import `org.springframework.ldap.odm.annotations.Transient` |
| `@DnAttribute` field still creates an attribute | `@DnAttribute` does not automatically exclude attribute mapping | Combine with `@Transient` if only the DN component is needed |
| Added `@Transient` yet old attribute remains | Annotation is not a data-deletion command | Use LDAP modify/remove or migration |
| Field does not appear/disappear in JSON as expected | Confused ODM mapping with JSON serialization | Use DTO or `@JsonIgnore` |
| Sensitive field is still readable via JNDI | `@Transient` is not an ACL | Restrict read permissions on the LDAP server |
| Manual search still returns attribute | `AttributesMapper` reads data directly, bypassing ODM mapping | Control returning attributes and mapper |
| Derived field is null in API | Missing computation logic after ODM load | Compute in service/factory or DTO |
| Added transient to a field that must be saved | Misclassified persistent data | Remove annotation and check schema |
| Update does not delete old attribute | ODM does not manage transient fields | Perform explicit modification |

## 13. Checklist Before Adding `@Transient` to a Field

Before marking a field, answer:

1. Does this value need to persist in LDAP after the application restarts?
2. Can the value be recomputed from existing attributes or the DN?
3. Does the value serve only a single request, screen, or task?
4. Do other systems need to read this value from the directory?
5. If mapping is omitted, will business data requiring synchronization be lost?
6. Is the field using `@DnAttribute` and needing to avoid attribute mapping?
7. Does the field need to be excluded separately from JSON/logs/caches?
8. If the attribute already exists in the directory, is data migration/cleanup needed?

If the field is durable business data, keep the mapping and fix the schema/converter/ACL if necessary. If the field is purely computed data or temporary state, `@Transient` is the right choice.

## 14. Practice Exercises

**Question 1.** Why can an unannotated Java field still become an LDAP attribute?

*Hint:* ODM maps fields by name by default; annotations customize the mapping.

**Question 2.** Which package does Spring LDAP's `@Transient` reside in?

*Hint:* `org.springframework.ldap.odm.annotations`.

**Question 3.** Field `displayLabel` is marked `@Transient`. When loading a new entity from LDAP, does ODM restore the previous label value?

*Hint:* No. ODM does not map this field; the application must recompute or set it after loading.

**Question 4.** What is the difference between Java `transient` and Spring LDAP `@Transient`?

*Hint:* One belongs to Java Serialization; the other controls ODM mapping.

**Question 5.** If `@DnAttribute("ou")` is used without `@Transient`, how can the field be mapped?

*Hint:* In addition to extracting the DN component, the field is still mapped as an LDAP attribute by default.

**Question 6.** Why must `@Transient` be added to a field with `@DnAttribute` when only the DN component is needed?

*Hint:* To prevent the field from also being persisted as an LDAP attribute.

**Question 7.** Does adding `@Transient` to a field whose attribute already exists in LDAP automatically delete that attribute?

*Hint:* No. The annotation only excludes the field from ODM mapping; deletion requires a separate modification.

**Question 8.** Does `@Transient` prevent Jackson from serializing a field?

*Hint:* No. DTOs or JSON configuration are the responsibility of the API layer.

**Question 9.** Is an `LdapTemplate.search(query, AttributesMapper)` query blocked by `@Transient`?

*Hint:* No. `AttributesMapper` is application-defined and can read attributes directly.

**Question 10.** Should a field holding an employee's email be marked transient if email must be synchronized across systems?

*Hint:* No, if LDAP is the storage source for that data. The field needs persistent mapping and a matching schema.

## 15. Key Takeaways

- Spring LDAP ODM maps fields to LDAP attributes by field name by default.
- **The proper `@Transient` package is `org.springframework.ldap.odm.annotations.Transient`**, placed on fields of an `@Entry` class.
- A transient field still exists on the Java object, but ODM does not map it when reading/writing LDAP.
- Derived fields, UI state, search scores, and temporary caches are appropriate use cases.
- Transient fields are not automatically recomputed after load; the application must assign or recompute them.
- **`@DnAttribute` does not automatically exclude a field from attribute mapping.** Combine `@DnAttribute` + `@Transient` when you only want to extract a value from the DN.
- Java `transient`, JPA `@Transient`, Spring Data Commons `@Transient`, and Jackson `@JsonIgnore` are different mechanisms.
- The annotation does not delete existing attributes, replace ACLs, hide fields from JSON/logs, or block JNDI/`AttributesMapper`.
- Test create, find, update, and pre-existing attribute cases to verify actual mapping behavior.
- If data is business information that belongs in the directory, do not mark it transient just to dodge schema errors.

**Official references:**

- [Spring LDAP — Object-Directory Mapping (ODM)](https://docs.spring.io/spring-ldap/reference/odm.html): default field mapping rules, `@Entry`, `@Id`, `@Attribute`, `@DnAttribute`, and `@Transient`.
- [Spring LDAP API — Transient](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/odm/annotations/Transient.html): target FIELD, retention RUNTIME, and purpose of excluding fields from LDAP persistence.
- [Spring LDAP API — Entry](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/odm/annotations/Entry.html): entity class and rule that fields are persisted unless marked Transient.
- [Spring LDAP — Repositories](https://docs.spring.io/spring-ldap/reference/repositories.html): repositories using ODM-annotated entities.
- [Spring LDAP API — LdapTemplate](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html): object mapping operations and direct LDAP operations.
- [Spring Data Commons — Transient](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/annotation/Transient.html): distinguishing mapping annotations from Java Serialization `transient`.
