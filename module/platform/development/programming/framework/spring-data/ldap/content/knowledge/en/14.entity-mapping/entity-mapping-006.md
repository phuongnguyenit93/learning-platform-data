# Mapping Attributes with `@Attribute`

In **Spring Data LDAP**, a Java application can read and update entries in a directory through repositories, or use **Spring LDAP Object-Directory Mapping (ODM)** with `LdapTemplate`. An LDAP entry is not an SQL row: it has a **Distinguished Name (DN)**, a set of `objectClass` values, and **schema-defined attributes**. When building a Java entity, you must specify which field corresponds to which LDAP attribute, whether data is returned as string or binary, which attributes are writable, and when a type converter is needed.

The **`org.springframework.ldap.odm.annotations.Attribute`** annotation serves exactly that purpose: describing how a **Java field** maps to an **LDAP attribute**. It is neither `javax.naming.directory.Attribute` (a JNDI result object) nor JPA's `@Column`.

This lesson focuses on **`@Attribute`**, with sufficient context on `@Entry`, `@Id`, `@DnAttribute`, and `@Transient`. After completing it, you will be able to:

- Map Java field names to LDAP attribute names accurately, even when the two names differ.
- Understand the four annotation options: `name`, `type`, `syntax`, and `readonly`, along with their default values.
- Represent single-valued, multi-valued, reference DN, and binary data with appropriate Java types.
- Distinguish DN identity from attribute data, avoiding unintended DN modifications.
- Create, read, and update entities using `LdapTemplate` or `LdapRepository`.
- Diagnose type-conversion errors, missing attributes, schema violations, and access permission errors; and test against an experimental directory.

## 1. From LDAP Entry to Java Entity

Suppose the directory serves the naming context `dc=example,dc=org` with two OUs:

```text
dc=example,dc=org
├── ou=people
│   ├── uid=lan
│   └── uid=mai
└── ou=groups
    └── cn=backend
```

Lan's entry can be represented in LDIF:

```ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Nguyen Thi Lan
sn: Nguyen
givenName: Thi Lan
mail: lan@example.org
mail: lan.work@example.org
description: Backend engineer
```

These parts play distinct roles:

| LDAP Data | Role | Java Equivalent |
| --- | --- | --- |
| `dn: uid=lan,ou=people,...` | Distinguished name, identifying the entry's position in the DIT | Field `@Id Name dn` |
| `objectClass` | Selects the entry types and schema-allowed attributes | `@Entry(objectClasses = {...})` |
| `uid: lan` | An entry attribute; also used as the RDN in this example | `@Attribute(name = "uid") String uid` |
| `cn: Nguyen Thi Lan` | Common name | `@Attribute(name = "cn") String fullName` |
| `sn: Nguyen` | Surname, required by `person` | `@Attribute(name = "sn") String surname` |
| `givenName: Thi Lan` | Given name | `@Attribute(name = "givenName") String givenName` |
| Two `mail` lines | Multi-valued LDAP attribute | `@Attribute(name = "mail") Set<String> emails` |

**`dn` and `uid` are not synonymous.** The DN is a path with parent components, whereas `uid` is an attribute value. Two entries can share `uid=lan` in two different OUs. If an entity only stores UID and drops the DN, the application might not know which entry to update.

## 2. Which Package Does `@Attribute` Belong To?

Correct import:

```java
import org.springframework.ldap.odm.annotations.Attribute;
```

It is an annotation placed on a **field** of a class annotated with `@Entry`:

```java
@Attribute(name = "cn")
private String fullName;
```

Spring LDAP ODM associates the `fullName` field with the entry's **`cn`** attribute. On **read**, ODM maps the LDAP value to the Java field; on **create/update**, ODM uses the mapping to build the attributes to write, except for fields configured as read-only or ignored.

Distinguish easily confused names:

```java
// Spring LDAP ODM mapping annotation:
org.springframework.ldap.odm.annotations.Attribute

// JNDI interface representing an attribute in lookup results:
javax.naming.directory.Attribute

// ORM/JPA annotation; does not create LDAP mapping:
jakarta.persistence.Column
```

Do not import the wrong one when adapting examples: Spring LDAP ODM does not use `@Column(name = "...")` to infer LDAP attribute names.

### 2.1. `@Attribute` is not required on every field

In Spring LDAP ODM, **unannotated fields can also be mapped using the field name itself**. For example:

```java
@Entry(objectClasses = {"top", "person"})
public class SimplePerson {
    @Id
    private Name dn;

    private String description; // LDAP attribute description

    @Attribute(name = "cn")
    private String fullName;    // LDAP attribute cn, not fullName
}
```

In the illustrative snippet, `javax.naming.Name` and `org.springframework.ldap.odm.annotations.Entry`/`Id` must be imported. An actual class must also satisfy the schema, such as ensuring `sn` is present when creating a `person` entry.

This is a key difference from the assumption "without `@Attribute`, it won't be persisted": **in Spring LDAP ODM, omitting an annotation does not necessarily mean omitting mapping**. To exclude a field from LDAP mapping, use **Spring LDAP ODM's `@Transient`**.

## 3. Four Options of `@Attribute`

The Javadoc of `org.springframework.ldap.odm.annotations.Attribute` defines four optional elements:

| Option | Type | Default Value | Purpose |
| --- | --- | --- | --- |
| `name` | `String` | `""` | LDAP attribute name; an empty string means use the Java field name |
| `type` | `Attribute.Type` | `STRING` | Indicates whether the JNDI value is treated as `String` or `byte[]` |
| `syntax` | `String` | `""` | OID of the LDAP syntax, assisting more accurate converter selection |
| `readonly` | `boolean` | `false` | Reads the field when present, but **does not persist** this field to LDAP |

Syntax examples:

```java
@Attribute(name = "cn")
private String fullName;

@Attribute(name = "jpegPhoto", type = Attribute.Type.BINARY)
private byte[] photo;

@Attribute(name = "modifyTimestamp", readonly = true)
private String modifiedAt;
```

**There is no `value` parameter in `@Attribute`.** Thus, `@Attribute("cn")` is not valid shorthand; you must write `@Attribute(name = "cn")`. This is a common mistake when coming from other Java annotations that have a `value()` element.

### 3.1. `name`: mapping when names differ

```java
@Attribute(name = "cn")
private String displayName;

@Attribute(name = "givenName")
private String firstName;

@Attribute(name = "sn")
private String surname;
```

LDAP uses standard schema names; Java can use domain-friendly names. The field name `displayName` will not make ODM access the LDAP attribute `displayName` once `name = "cn"` is declared.

Conversely:

```java
@Attribute
private String description;
```

and:

```java
@Attribute(name = "description")
private String description;
```

both map to the `description` attribute because `name` defaults to empty. **Only use real names present in the schema**; do not invent a new LDAP name like `employeeNickname` expecting the directory to accept it if the schema does not support it.

### 3.2. `type`: `STRING` or `BINARY`

```java
@Attribute(name = "cn", type = Attribute.Type.STRING)
private String fullName;

@Attribute(name = "jpegPhoto", type = Attribute.Type.BINARY)
private byte[] jpegPhoto;
```

`STRING` is the default, while `BINARY` indicates the data is handled as `byte[]` when JNDI/ODM exchanges data with LDAP. It **does not convert images to strings**, is not Base64, and is not security encryption. Details are in Section 7.

### 3.3. `syntax`: OID representing LDAP syntax

```java
@Attribute(
    name = "modifyTimestamp",
    syntax = "1.3.6.1.4.1.1466.115.121.1.24",
    readonly = true
)
private String modifiedAt;
```

The OID in the example is the **Generalized Time** LDAP syntax. `syntax` guides selection and accuracy of **value conversion** in ODM, depending on registered converters; it **does not change the server's schema** and **does not automatically guarantee** an arbitrary `Instant` field converts properly if a converter is missing. `String` is used in the example for safe illustration; when Java time types are needed, an appropriate converter and parser must be used.

### 3.4. `readonly`: read without writing

```java
@Attribute(name = "createTimestamp", readonly = true)
private String createdAt;

@Attribute(name = "modifyTimestamp", readonly = true)
private String modifiedAt;
```

These are examples of **operational attributes** typically maintained by the server. When returned, the application can inspect them via the entity, while ODM avoids writing them back to LDAP when persisting the entity.

**`readonly = true` is solely a client-side mapping option**, not an ACL; it does not prevent Java code from calling a setter and does not make the whole entity immutable. Actual read/write permissions remain controlled by the LDAP server.

## 4. Complete Entity Example with `@Attribute`

An ODM class suitable for an `inetOrgPerson` entry:

```java
import java.util.LinkedHashSet;
import java.util.Set;
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;
import org.springframework.ldap.odm.annotations.Transient;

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
    private String fullName;

    @Attribute(name = "sn")
    private String surname;

    @Attribute(name = "givenName")
    private String givenName;

    @Attribute(name = "mail")
    private Set<String> emails = new LinkedHashSet<>();

    @Attribute(name = "description")
    private String description;

    @Attribute(name = "jpegPhoto", type = Attribute.Type.BINARY)
    private byte[] photo;

    @Attribute(name = "modifyTimestamp", readonly = true)
    private String modifiedAt;

    @Transient
    private String uiLabel;

    public PersonEntry() {
        // No-arg constructor for ODM.
    }

    public Name getDn() { return dn; }
    public void setDn(Name dn) { this.dn = dn; }

    public String getUid() { return uid; }
    public void setUid(String uid) { this.uid = uid; }

    public String getFullName() { return fullName; }
    public void setFullName(String fullName) { this.fullName = fullName; }

    public String getSurname() { return surname; }
    public void setSurname(String surname) { this.surname = surname; }

    public String getGivenName() { return givenName; }
    public void setGivenName(String givenName) { this.givenName = givenName; }

    public Set<String> getEmails() { return emails; }
    public void setEmails(Set<String> emails) {
        this.emails = emails == null
                ? new LinkedHashSet<>()
                : new LinkedHashSet<>(emails);
    }

    public String getDescription() { return description; }
    public void setDescription(String description) {
        this.description = description;
    }

    public byte[] getPhoto() {
        return photo == null ? null : photo.clone();
    }
    public void setPhoto(byte[] photo) {
        this.photo = photo == null ? null : photo.clone();
    }

    public String getModifiedAt() { return modifiedAt; }

    public String getUiLabel() { return uiLabel; }
    public void setUiLabel(String uiLabel) { this.uiLabel = uiLabel; }
}
```

Structure explanation:

- **`@Entry`** specifies the base for the entry group and the `objectClass` values to map. When creating entries, the class list must match the server schema; for instance, `person` requires `cn` and `sn`.
- **`@Id Name dn`** holds the DN; it should not be replaced with `Long id` or only `String uid` because LDAP identifies entries by DN.
- **`@Attribute`** links a field to an attribute with the corresponding name/schema.
- **`Set<String> emails`** illustrates a multi-valued attribute. For ordinary LDAP attributes, value ordering is not meaningful; do not assign a "primary email" role based on the first element.
- **`photo`** must keep raw bytes; do not call `new String(photo)`.
- **`modifiedAt`** is server-maintained data; `readonly=true` prevents ODM from attempting to write it back.
- **`uiLabel`** is application display state with no corresponding LDAP attribute; `@Transient` makes ODM skip this field.

The example above is pedagogical: in a real application, getters/setters, collection types, `null` handling, and copying methods should be adapted to requirements; do not expose every field as arbitrarily client-writable API data.

## 5. Java Field Names Do Not Always Match LDAP Names

A typical mismatch occurs when Java source code and LDAP schema follow different naming conventions:

| Java Field | LDAP Attribute | Appropriate Declaration |
| --- | --- | --- |
| `fullName` | `cn` | `@Attribute(name = "cn")` |
| `surname` | `sn` | `@Attribute(name = "sn")` |
| `firstName` | `givenName` | `@Attribute(name = "givenName")` |
| `emails` | `mail` | `@Attribute(name = "mail")` |
| `photo` | `jpegPhoto` | `@Attribute(name = "jpegPhoto", type = BINARY)` |
| `description` | `description` | Optional annotation or `@Attribute` |
| `modifiedAt` | `modifyTimestamp` | `@Attribute(name = "modifyTimestamp", readonly = true)` |

**Do not guess attribute names from UI labels.** For example, "display name" in the UI might come from `cn` or `displayName`; those are two different LDAP attribute names. Changing `@Attribute(name = "cn")` to `name = "displayName"` in code changes the **LDAP data source**, not just the Java property name.

### 5.1. Name not in schema

If you declare:

```java
@Attribute(name = "favoriteProgrammingLanguage")
private String favoriteLanguage;
```

but the directory lacks the `favoriteProgrammingLanguage` attribute type or the entry's `objectClass` does not permit it, the server may reject Add/Modify with a schema error such as `undefinedAttributeType` or `objectClassViolation`. The annotation only describes client-side mapping; it **does not register new attributes in the LDAP schema**.

For organization-specific attributes, follow a schema governance process covering OID, matching rule, syntax, permissions, and testing before deploying the mapping to production.

## 6. Single-Valued, Multi-Valued Data, and Missing Attributes

### 6.1. Single values

```java
@Attribute(name = "cn")
private String fullName;

@Attribute(name = "sn")
private String surname;
```

These fields represent single string values. A schema-defined single-valued attribute may hold at most one value; **a Java `String` will not make the server allow** modifying an inherently multi-valued attribute inconsistently, or vice versa.

If a field reads back as `null`, it does not necessarily mean the entry lacks that attribute: results may also be restricted by ACLs or search controls. For a mandatory field like `sn` in `person`, inspect data/schema and permissions if a loaded record is missing the field.

### 6.2. Multi-valued data

LDIF:

```ldif
dn: uid=lan,ou=people,dc=example,dc=org
mail: lan@example.org
mail: lan.work@example.org
```

In Java:

```java
@Attribute(name = "mail")
private Set<String> emails = new LinkedHashSet<>();
```

To add an email:

```java
PersonEntry person = /* entity just read from LDAP */;
person.getEmails().add("lan.personal@example.org");
ldapTemplate.update(person);
```

The example assumes an `ldapTemplate` variable of type `LdapTemplate` and a valid `person` entity. On update, ODM computes the required changes based on mapped fields.

**Do not assume LDAP value ordering.** If business logic needs to distinguish "primary email" from "secondary email", the schema or application rules must express that explicitly. Treating the first element of a `Set` or `Attribute.get()` as "primary" is unreliable.

### 6.3. `null`, empty collections, and deleting attributes

When creating a new entry, optional attributes without values can usually be omitted. When **updating**, however, setting a field to `null` or an empty collection may delete the LDAP attribute depending on mapping rules, converters, and the update path in use.

Therefore, distinguish three business intents:

1. **Leave unchanged** the current attribute.
2. **Set** the attribute to a new set of values.
3. **Remove** the existing attribute.

In particular, a PATCH-style endpoint should not take a request omitting `mail`, blindly call `entity.setEmails(null)`, and run `update`. Load the entity, modify only the fields the request **actually asks to change**, and verify behavior against a test directory. When you need exact ADD/REMOVE/REPLACE control over individual values, `LdapTemplate.modifyAttributes(...)` or `DirContextOperations` can be more appropriate than whole-entity updates.

### 6.4. Attribute values that are DNs

LDAP groups often have attributes storing **member DNs**, for example:

```ldif
dn: cn=backend,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfUniqueNames
cn: backend
uniqueMember: uid=lan,ou=people,dc=example,dc=org
```

Instead of treating each DN as an arbitrary string:

```java
import java.util.Set;
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=groups",
    objectClasses = {"top", "groupOfUniqueNames"}
)
public class DirectoryGroup {

    @Id
    private Name dn;

    @Attribute(name = "cn")
    private String name;

    @Attribute(name = "uniqueMember")
    private Set<Name> memberDns;

    public DirectoryGroup() {}
    // Getters/setters and DN construction omitted.
}
```

Spring LDAP ODM supports `javax.naming.Name` values for DN attributes, enabling membership diffs via **distinguished name comparison** rather than raw DN string comparison. This is practically useful when a member DN has varying escaping/formatting while structurally referring to the same DN.

**Caution:** `uniqueMember` has its own syntax/representation (which can include a unique identifier); the example above uses the simple case where values are plain DNs. Check the actual schema and data before choosing `Set<Name>`.

## 7. Mapping Binary Data with `type = BINARY`

LDAP attributes like `jpegPhoto` or certain certificate forms are not text. With ODM:

```java
@Attribute(
    name = "jpegPhoto",
    type = Attribute.Type.BINARY
)
private byte[] jpegPhoto;
```

JNDI represents recognized binary attributes as `byte[]`. When accessing data via other paths—such as using an `AttributesMapper` manually to read a custom attribute—you also need to verify that the **JNDI LDAP provider** recognizes that attribute as binary. With supporting providers, an additional list of binary attributes can be configured via an environment property:

```text
java.naming.ldap.attributes.binary=customBlob objectGUID
```

This is an example for **custom/server-specific attributes**, not a requirement for every `jpegPhoto`. `objectGUID` is Active Directory-specific and does not exist in all directories. `@Attribute(type = BINARY)` is an ODM descriptor; do not assume this annotation automatically alters every other JNDI read path using a separate `ContextSource`.

### 7.1. Do not arbitrarily convert bytes to `String`

```java
byte[] photo = person.getPhoto();

// WRONG: JPEG is not a UTF-8 string.
String broken = new String(photo, java.nio.charset.StandardCharsets.UTF_8);

// RIGHT when an API genuinely needs reversible text representation of bytes:
String base64 = java.util.Base64.getEncoder().encodeToString(photo);
```

Base64 is **encoding**, not encryption. If an API needs to return a JPEG image over HTTP, it can typically return the bytes with an appropriate media type after validating the format and view permissions. Do not log binary or Base64 contents of personal data for diagnostics.

### 7.2. `byte[]` is a mutable object

If an entity stores a `byte[]`, a getter returning the internal array directly lets callers mutate its contents without using the setter. The `PersonEntry` example in Section 4 returns a **copy** via `photo.clone()`. When checking results, use `Arrays.equals(expected, actual)`; do not use `byte[].equals(...)`, because that performs reference comparison.

An entity with a large `jpegPhoto` can also make list queries memory-heavy. For a directory listing API that only needs `cn` and `mail`, use `LdapTemplate.search` with selected returned attributes, then load photos separately by DN when authorized. Enforce data size limits and validate image/file formats.

## 8. `syntax` and Java Type Conversion

An LDAP schema defines **attribute syntaxes**, such as Directory String, DN, or Generalized Time. A syntax has an **OID**, and `@Attribute`'s `syntax` element lets ODM incorporate this information into conversion decisions.

Example:

```java
@Attribute(
    name = "modifyTimestamp",
    syntax = "1.3.6.1.4.1.1466.115.121.1.24",
    readonly = true
)
private String modifiedAt;
```

A generalized time value may appear as:

```text
20261126101530Z
```

**Do not treat it as an ISO 8601 format that can be passed directly to `Instant.parse(...)`**; LDAP Generalized Time has its own rules, including precision and timezone representation depending on the value. If the application wants to store it in an `Instant` field, a converter/parser supporting all formats the server actually returns is required.

### 8.1. ODM Converters

Spring LDAP ODM supports type conversion via converters and, in modern versions, can integrate **Spring's `ConversionService`**. Per the documentation, in a Spring Boot application with compatible ODM configuration, a `Converter` registered as a bean can be used by ODM.

Conceptual diagram:

```text
LDAP modifyTimestamp (Generalized Time string)
             │
             ▼
ODM reads @Attribute(name, syntax)
             │
             ▼
Converter<String, Instant>  (if supported/configured)
             │
             ▼
Java Instant
```

In projects not using ODM auto-configuration, you can configure an `ObjectDirectoryMapper` and attach it to `LdapTemplate` via `setObjectDirectoryMapper(...)` according to your Spring LDAP version. Converter interfaces/registration have evolved across versions, so check the documentation for your specific version.

**Limitations of `syntax`:**

- Does not create new attributes/schemas on the LDAP server.
- Does not turn the JNDI provider into a universal decoder for every data type.
- Does not automatically resolve mismatches between the Java field, syntax, and actual data.
- Does not validate whether a value satisfies business rules or falls within access permissions.

When a conversion error occurs, first inspect the **attribute name**, the actual JNDI type (`String` or `byte[]`), the syntax published by the server schema, and the registered converters. Do not force a binary attribute into a `String` just to avoid an exception.

## 9. `readonly`: Data Read from the Server, Managed by the Server

Directories have many **operational attributes** that clients should not update through entities:

```java
@Attribute(name = "createTimestamp", readonly = true)
private String createdAt;

@Attribute(name = "modifyTimestamp", readonly = true)
private String modifiedAt;
```

`readonly = true` ensures the field is **not persisted back to LDAP by ODM**. However, there are two caveats:

1. **Operational attributes are often not returned by default searches**, depending on the server and client attribute requests. If `modifiedAt` remains `null` even though the entry has `modifyTimestamp`, check search controls, attribute selection (for example `+` if supported by the server), ACLs, and mapping behavior.
2. **The server remains the source of truth.** Changing `modifiedAt` on the Java object does not make it the LDAP value written; to observe the actual update timestamp, re-read after the operation.

If an attribute is only read-only in **business logic** (for example, regular users cannot edit department) while admins can edit it, setting `readonly=true` on a shared entity will also block admin writes through ODM. When role-based authorization is needed, rely primarily on **server ACLs/policies and the service layer**, not just an annotation flag.

### 9.1. When to use `@Transient` instead of `readonly`?

| Field | Annotation | Reason |
| --- | --- | --- |
| `modifiedAt` populated from LDAP's `modifyTimestamp` | `@Attribute(readonly = true)` | **Want to read** from directory, **not write** |
| `displayLabel` concatenated from `cn` + `uid` in Java | `@Transient` | No corresponding LDAP attribute |
| `sessionToken` temporarily held by application | `@Transient` or omit from LDAP entity | Do not persist to directory |
| `fullName` needing both read and write of `cn` | `@Attribute(name = "cn")` | Bidirectional mapping |

Do not confuse `@Transient` with `readonly`: one **skips mapping altogether**; the other **maps on read but does not persist**.

## 10. `@Attribute` and Related Annotations

A valid ODM entity combines multiple metadata annotations, each with a distinct job:

| Annotation | Placed On | Role | Usually Required? |
| --- | --- | --- | --- |
| `@Entry` | Class | Specifies `objectClass` values and optional base | **Yes** for ODM entities |
| `@Id` | Field of type `Name` | Specifies the entry's DN | **Yes** for ODM entities |
| `@Attribute` | Field | Maps attribute name/type/syntax/read-only | Optional if field name matches attribute name |
| `@DnAttribute` | `String` field | Maps DN/RDN components | When reading/computing DN from fields |
| `@Transient` | Field | Does not persist field as an LDAP attribute | When field is application-only |

### 10.1. `@DnAttribute` does not replace `@Attribute`

Example:

```java
@DnAttribute(value = "uid")
@Attribute(name = "uid")
private String uid;
```

The `uid` field represents both an RDN component and an LDAP attribute. However, the two concepts **are not identical**: one is a value used to name the entry, and the other is an attribute stored in the entry.

According to ODM documentation, a field with `@DnAttribute` can still **be mapped as an LDAP attribute**, unless you combine it with `@Transient` to avoid persisting it as an attribute. Example of an OU component used solely to compute DN location:

```java
@DnAttribute(value = "ou")
@Transient
private String organizationalUnit;
```

This illustrates a **DN-only** field; when applying it to a real entity, verify the DN structure, `@Entry(base=...)`, index position, and DN create/update behavior in your ODM version. Do not add `@Transient` to `uid` if the business rules/schema still require the `uid` attribute on the entry.

### 10.2. Modifying an attribute vs. changing the DN

If Lan's `mail` is changed:

```text
Before: uid=lan,ou=people,dc=example,dc=org
After:  uid=lan,ou=people,dc=example,dc=org
```

that is usually an **LDAP Modify attribute** operation.

If `uid=lan` is changed to `uid=lan.nguyen` in the DN:

```text
Before: uid=lan,ou=people,dc=example,dc=org
After:  uid=lan.nguyen,ou=people,dc=example,dc=org
```

that is an identity change (**Modify DN**). Some ODM update paths may perform a delete/recreate sequence when the DN computed from `@DnAttribute` changes, rather than automatically matching an atomic Modify DN. For rename/move workflows, explicitly decide whether `LdapTemplate.rename(oldDn, newDn)` and updating DN references like `member`/`manager` are required.

## 11. Creating, Reading, and Updating Entities with `LdapTemplate`

Assume `LdapContextSource` uses:

```text
LDAP URL    : ldaps://directory.example.org:636
Context base: dc=example,dc=org
Bind DN     : uid=app-writer,ou=services,dc=example,dc=org
```

The OU `ou=people,dc=example,dc=org` already exists, the service account has create/modify permissions on that branch, and the schema permits `inetOrgPerson`. DNs passed to the API in the examples below are built **relative to the context base**.

### 11.1. Creating an entry

```java
import java.util.Set;
import javax.naming.Name;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public class PersonCrudService {
    private final LdapTemplate ldapTemplate;

    public PersonCrudService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public Name createLan() {
        Name dn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", "lan")
                .build();

        PersonEntry person = new PersonEntry();
        person.setDn(dn);
        person.setUid("lan");
        person.setFullName("Nguyen Thi Lan");
        person.setSurname("Nguyen");
        person.setGivenName("Thi Lan");
        person.setEmails(Set.of("lan@example.org"));
        person.setDescription("Backend engineer");

        ldapTemplate.create(person);
        return dn;
    }
}
```

`LdapTemplate.create(person)` uses ODM mapping and `@Entry(objectClasses=...)` to create the entry. With `ContextSource` configured with base `dc=example,dc=org`, the DN `uid=lan,ou=people` must point to the expected location; verify consistency across `@Entry.base`, `@Id`, and the context base in your project.

**Note:** the example intentionally does not set `modifyTimestamp` because that field is marked read-only and the server is responsible for populating it. Test against a test directory since the server may enforce schemas, naming rules, or additional constraints.

### 11.2. Reading by DN

```java
import javax.naming.Name;
import org.springframework.ldap.core.LdapTemplate;

PersonEntry loaded =
        ldapTemplate.findByDn(dn, PersonEntry.class);

if (loaded != null) {
    System.out.println(loaded.getFullName());
    System.out.println(loaded.getEmails());
}
```

This snippet assumes `ldapTemplate` and `dn` are already in scope. This read approach is especially fitting when the DN is known; there is no need to search by `uid` just to retrieve an already precisely identified entry.

### 11.3. Reading with a safe filter

```java
import java.util.List;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;

public List<PersonEntry> findByUid(LdapTemplate ldapTemplate, String uid) {
    LdapQuery query = LdapQueryBuilder.query()
            .base("ou=people")
            .where("objectClass").is("inetOrgPerson")
            .and("uid").is(uid);

    return ldapTemplate.find(query, PersonEntry.class);
}
```

`.is(uid)` creates an equality filter and escapes input per filter syntax. **Do not** build `"(&(objectClass=inetOrgPerson)(uid=" + uid + "))"` from client-supplied values, because characters like `*`, `(`, and `)` carry special meaning in LDAP filters.

If `@Entry(base = "ou=people")` already scopes the entity type, carefully consider specifying `.base("ou=people")` so you do not select the wrong search base depending on version/configuration. Against a test directory, verify the resulting DN and actual filter when combining query base with mapping base.

### 11.4. Updating an attribute

```java
PersonEntry person =
        ldapTemplate.findByDn(dn, PersonEntry.class);

person.setDescription("Platform engineer");
ldapTemplate.update(person);
```

Calling `update` uses mapping to compare and persist changes as supported by ODM. **Do not treat this as a general-purpose multi-entry transaction.** If concurrent updates modify the same entry, lost updates can occur; workflows requiring overwrite protection may need assertions/versioning/controls as supported by the server.

### 11.5. Spring Data LDAP repository

```java
import java.util.List;
import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository
        extends LdapRepository<PersonEntry> {

    List<PersonEntry> findByUid(String uid);
}
```

The repository uses the ODM entity to provide `findById(Name)`, `save(...)`, `deleteById(Name)`, and derived attribute queries. **Spring Data LDAP does not create schemas, OUs, or indexes on the LDAP server** from annotations like an SQL DDL mechanism. Before use, configure TLS connections, base, and permissions, and test real field mappings.

## 12. When to Use `@Attribute` vs. `AttributesMapper`?

`@Attribute` belongs to the **ODM entity model**, whereas `AttributesMapper<T>` is a callback converting a search result's attribute set into any desired Java object:

| Need | Solution | Example |
| --- | --- | --- |
| Manage full `PersonEntry` entity | ODM + `@Attribute` | `ldapTemplate.create/update(person)` |
| Repository CRUD by DN | `LdapRepository<PersonEntry>` | `findById`, `save` |
| Fetch only name and email for a directory page | `AttributesMapper<Dto>` | No need to map every entity field |
| Fetch both DN and data for identification | `ContextMapper<Dto>` | Use `DirContextOperations.getNameInNamespace()` |
| Precisely modify one value of a multi-valued attribute | `modifyAttributes` or `DirContextOperations` | ADD/REMOVE a `mail` address |
| Rename/move DN | `LdapTemplate.rename` | Intentional Modify DN |

Avoid pulling `jpegPhoto` or all sensitive attributes in a listing endpoint that only displays `cn`. LDAP queries can request restricted returned attributes; specific optimizations must ensure mappers/entities still receive the data they actually need.

## 13. Schema, ACLs, and Security Cannot Be Replaced by Annotations

A syntactically valid `@Attribute(name = "mail")` can still fail to read or write for several reasons.

### 13.1. `objectClass` and `MUST`/`MAY`

For example, `person` has **mandatory** attributes such as `cn` and `sn`. `inetOrgPerson` expands usable attributes such as `uid`, `givenName`, and `mail`. If an application creates an entry without `sn`, the server may report **`objectClassViolation (65)`**, regardless of whether the Java field is properly annotated with `@Attribute`.

Likewise, using an attribute not permitted by the object class/schema will be rejected by the server. **Annotations do not automatically extend the schema.**

### 13.2. Read permissions differ from write permissions

A service account permitted to read `mail` may not be permitted to edit it. ACLs might allow only an admin group to update `departmentNumber` or `description`. An `insufficientAccessRights (50)` error must be handled as an authorization/permission failure, not automatically retried with stronger bind credentials or by disabling security checks.

### 13.3. Do not log sensitive data

Avoid logging:

- Passwords/bind credentials and authentication attributes.
- `jpegPhoto` images, certificates, or Base64 of user data.
- Full DNs, emails, group memberships, or attribute sets unless permitted by policy.
- Raw LDAP filters containing sensitive inputs.

Instead, log the **operation type**, **non-sensitive attribute names**, error codes, processing duration, and an appropriate correlation ID. Always use LDAPS or StartTLS with properly configured certificate and hostname verification.

### 13.4. Do not treat `readonly` as authorization

`@Attribute(readonly = true)` prevents **ODM's persist path** from writing that attribute, but other code using `LdapTemplate.modifyAttributes`, JNDI, or external tools can still attempt edits. **Server ACLs are the security boundary**, and the service layer must enforce business authorization.

## 14. Common Errors When Using `@Attribute`

| Symptom | Common Cause | How to Handle |
| --- | --- | --- |
| `fullName` field has no data | Forgot `name = "cn"`, so ODM looks for `fullName` by field name | Add `@Attribute(name = "cn")` |
| `@Attribute("cn")` fails to compile | Annotation has no `value()` element | Use `@Attribute(name = "cn")` |
| Unannotated field gets persisted | ODM maps fields by name by default | Use `@Transient` for application-only fields |
| `ClassCastException` from `jpegPhoto` | Using `String`/default `STRING` for binary | Use `byte[]` and `type = BINARY`, check JNDI |
| Custom binary attribute returns `String` | JNDI provider does not recognize the binary attribute name | Check schema and `java.naming.ldap.attributes.binary` |
| Collection holds only one `mail` value | Field declared as `String` or mapper reads a single value | Use an appropriate multi-valued type and test |
| `Set` order changes break tests | Tests assume LDAP values are ordered | Compare value sets, not element positions |
| `modifyTimestamp` is always `null` | Operational attribute not returned by search or blocked by ACL | Check returned attributes and server settings |
| Error when updating an operational attribute | Field lacks `readonly=true` | Mark read-only and re-read after update |
| Java field is `Instant` but conversion fails | Missing converter or misunderstood LDAP syntax | Declare right syntax and use a verified converter/parser |
| `objectClassViolation (65)` | Missing MUST attribute or disallowed attribute | Check `@Entry`, schema, `cn`/`sn` |
| `undefinedAttributeType (17)` | Attribute name does not exist in schema | Check exact name and server schema |
| `noSuchObject (32)` | Wrong DN/base or missing parent | Check `ContextSource` base, `@Entry.base`, and DN |
| `insufficientAccessRights (50)` | Bind principal lacks permissions | Check ACLs and service account |
| Editing `uid` and saving moves DN unexpectedly | Confused UID attribute with RDN/DN | Check `@Id`/`@DnAttribute` and use Modify DN when needed |
| Updating one field wipes another attribute | Missing/null field mapping, whole-entity update, or stale data | Update only intended fields; integration test; consider targeted Modify |
| Repository cannot read entity after OU move | `@Entry.base` is pinned to the old branch | Check new DN and search base design |

## 15. Testing Workflow for `@Attribute` Mappings

Testing requires two levels: **unit tests for Java declarations/code** and **integration tests against a real or embedded directory** with a matching schema. Do not rely solely on mocked repositories to conclude the server accepts all attributes.

### 15.1. Unit tests verifying annotation metadata

You can verify annotations via Java Reflection without an LDAP server:

```java
import java.lang.reflect.Field;
import org.springframework.ldap.odm.annotations.Attribute;

Field fullNameField = PersonEntry.class
        .getDeclaredField("fullName");
Attribute fullNameMapping =
        fullNameField.getAnnotation(Attribute.class);

if (fullNameMapping == null
        || !"cn".equals(fullNameMapping.name())
        || fullNameMapping.type() != Attribute.Type.STRING) {
    throw new AssertionError("cn mapping is incorrect");
}

Field photoField = PersonEntry.class
        .getDeclaredField("photo");
Attribute photoMapping = photoField.getAnnotation(Attribute.class);
if (photoMapping.type() != Attribute.Type.BINARY) {
    throw new AssertionError("jpegPhoto must be binary");
}

Field modifiedAtField = PersonEntry.class
        .getDeclaredField("modifiedAt");
if (!modifiedAtField.getAnnotation(Attribute.class).readonly()) {
    throw new AssertionError("modifyTimestamp must be read-only");
}
```

This snippet assumes a test method context that may declare `throws ReflectiveOperationException`. It verifies **annotation metadata**, not that the server actually has `jpegPhoto` or `modifyTimestamp`.

### 15.2. Integration tests for creating and reading entries

In the test directory, prepare:

```text
dc=example,dc=org
└── ou=people
    └── uid=lan
```

Steps:

1. **Create entry** `inetOrgPerson` with `uid`, `cn`, `sn`, and two `mail` values.
2. **Read via ODM** with `findByDn`; verify `fullName` comes from `cn`, `surname` from `sn`, and `emails` contains **exactly two elements**.
3. **Read missing field** `description`; verify code handles `null` per application conventions.
4. **Update description**, then re-read to verify the right field changed without losing `cn`, `sn`, or `mail`.
5. **Add/remove an email**, checking the final values and verifying other emails remain intact.
6. **Verify read-only**: server returns `modifyTimestamp` when requested; ODM does not attempt to write it on update.
7. **Verify photo**: write/read `jpegPhoto` with test bytes, compare with `Arrays.equals(expected, actual)` without converting to String.
8. **Test schema errors**: omit `sn` on a new entry or declare a disallowed attribute; verify the server returns an appropriate error.
9. **Test ACLs**: use a read-only principal and attempt an update; the application must handle the permission error.
10. **Test DN**: verify `@Id Name dn` reflects the expected base and entry; test rename/move in a test branch if required by business logic.

### 15.3. Testing null handling and concurrency

Specifically test:

- A request that changes only `description` **without sending `mail`**: is `mail` lost after mapping/update?
- Two clients read and edit different fields concurrently: does one update overwrite the other client's new data?
- Multi-valued attributes: adding a duplicate email, removing a non-existent email, empty set state.
- Schema marks an attribute as **SINGLE-VALUE**: does the server properly reject a two-element `Set<String>`?
- Large binary fields: are size/timeout limits enforced and bulk image fetches avoided?
- Operational attributes only appear when the search request asks for the right attribute set or the server permits it.

**Do not rely on a reflection unit test to conclude mappings work end-to-end.** Unit tests catch annotation typos; integration tests verify conversions, DIT, schema, and ACLs.

## 16. Practice Exercises

### Exercise 1. Rename a Java field while keeping the LDAP schema unchanged

You want to rename field `fullName` to `displayLabel` while still reading from `cn`. What should you change?

*Hint:* Rename the Java field and keep `@Attribute(name = "cn")`. Do not change the LDAP attribute to `displayLabel` if the server only has `cn`.

### Exercise 2. Mapping multiple emails

An entry has two `mail` values. Why might `String email` fail to meet business needs?

*Hint:* LDAP attributes can be multi-valued; use `Set<String> emails` or an ODM-supported collection type. Do not rely on value ordering.

### Exercise 3. Reading a JPEG photo

You see `jpegPhoto:: ...` in LDIF. What type and annotation should the Java field have?

*Hint:* `byte[]` and `@Attribute(name = "jpegPhoto", type = Attribute.Type.BINARY)`. The `::` notation is LDIF Base64 representation; it does not mean you should call `new String(bytes)`.

### Exercise 4. Server-managed timestamp attribute

You want to display `modifyTimestamp` without writing it back when saving the entity. What should you choose?

*Hint:* `@Attribute(name = "modifyTimestamp", readonly = true)`; check ACLs and returned attributes to retrieve the operational attribute.

### Exercise 5. `syntax` and Java `Instant`

You add `syntax` with the Generalized Time OID and change the field to `Instant`. Is that automatically enough?

*Hint:* Not necessarily. You need a compatible LDAP Generalized Time converter/parser, because an OID alone does not create a converter or alter the schema.

### Exercise 6. UI-only field

Field `uiLabel` is only used to concatenate display name and ID on a web page. Why should you add `@Transient`?

*Hint:* ODM can map fields by name by default; `@Transient` ensures it does not attempt to persist `uiLabel` as an LDAP attribute.

### Exercise 7. Group data by DN

A `groupOfUniqueNames` group contains multiple `uniqueMember` values that are DNs. Should you use `Set<String>` or `Set<Name>`?

*Hint:* When the values are ordinary DNs, `Set<Name>` leverages ODM's DN comparison support instead of using strings with varying escaping styles; still verify the real schema.

### Exercise 8. Rename

Does changing `uid` in Java automatically and safely move an entry from `uid=lan,...` to `uid=lan.nguyen,...`?

*Hint:* Do not assume so. RDN/DN is identity; review `@Id`/`@DnAttribute` and prefer explicit Modify DN operations when business logic requires an atomic rename/move.

## 17. Key Takeaways

- **`@Attribute`** belongs to package **`org.springframework.ldap.odm.annotations`**, placed on **Java fields** in an `@Entry` entity to describe LDAP attributes.
- Its four elements are **`name`**, **`type`**, **`syntax`**, and **`readonly`**. Defaults are `""`, `STRING`, `""`, and `false`, respectively.
- If `name` is empty or `@Attribute` is omitted, Spring LDAP ODM can use the **Java field name** as the attribute name. To **skip mapping**, use `@Transient`.
- `@Attribute(name = "cn")` maps any Java name to `cn`; `@Attribute("cn")` **is not valid annotation syntax**.
- `String` suits string data, `Set<String>` suits multi-valued attributes, `Set<Name>` is useful for reference DNs, and `byte[]` with `type = BINARY` is used for binary data.
- `syntax` assists converters with LDAP syntax, **without creating schemas/converters**. `readonly=true` prevents ODM from persisting the field, **without replacing ACLs**.
- `@Id Name dn` is the hierarchical identifier; attributes like `uid` cannot replace the DN. Changing a DN is a separate **Modify DN** operation.
- Every mapping must be verified against **schema, `objectClass`, DN/base, ACLs, TLS, and real data** on a test directory before production use.

**Official references:**

- [Spring LDAP — Object-Directory Mapping (ODM)](https://docs.spring.io/spring-ldap/reference/odm.html): `@Entry`, `@Id`, `@Attribute`, `@DnAttribute`, `@Transient`, entity and group DN examples.
- [Spring LDAP Javadoc — Attribute](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/odm/annotations/Attribute.html): details of `name`, `type`, `syntax`, `readonly`, and defaults.
- [Spring LDAP Javadoc — Attribute.Type](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/odm/annotations/Attribute.Type.html): `STRING` and `BINARY`.
- [Spring LDAP Javadoc — LdapTemplate](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/LdapTemplate.html): `create`, `findByDn`, `find`, `update`, and attribute operations.
- [Spring Data LDAP Javadoc — LdapRepository](https://docs.spring.io/spring-data/ldap/docs/current/api/org/springframework/data/ldap/repository/LdapRepository.html): CRUD repositories by `Name` and LDAP queries.
- [Spring Data LDAP — Reference Documentation](https://docs.spring.io/spring-data/ldap/reference/): repositories, query methods, and LDAP mapping.
- [RFC 4512 — LDAP Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512): entries, attribute types, syntaxes, and schemas.
- [RFC 4511 — LDAP Protocol](https://www.rfc-editor.org/rfc/rfc4511): Search, Add, Modify, Delete, Modify DN, and result codes.
- [RFC 4514 — LDAP DN Representation](https://www.rfc-editor.org/rfc/rfc4514): DN and RDN.
- [RFC 4515 — LDAP Search Filter Representation](https://www.rfc-editor.org/rfc/rfc4515): filters and input value escaping.
