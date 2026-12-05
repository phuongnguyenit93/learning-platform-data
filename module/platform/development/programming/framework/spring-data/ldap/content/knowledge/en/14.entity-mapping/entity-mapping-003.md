# Defining Entities with `@Entry` and `objectClasses`

> **Chapter:** Entity Mapping  
> **Module:** SPRING_DATA_LDAP — accessing directories with Spring Data LDAP repositories and Spring LDAP, mapping hierarchical LDAP entries to Java objects for querying, CRUD, and testing.

## Learning Objectives

After this lesson, you will be able to:

1. Explain the differences between an **LDAP entry**, an **`objectClass` in the schema**, and a **Java entity annotated with `@Entry`**.
2. Correctly declare `@Entry(objectClasses = {...}, base = "...")`, `@Id`, `@Attribute`, `@DnAttribute`, and `@Transient` for a Spring Data LDAP entity.
3. Read the class chain `top → person → organizationalPerson → inetOrgPerson`, identify `MUST` and `MAY` attributes, and avoid schema errors when creating entries.
4. Understand how DN, RDN, and base DN components combine when mapping or creating new entries.
5. Use the entity in `LdapRepository` or `LdapTemplate`, verify results with a test directory, and diagnose common mapping errors.

## 1. From LDAP Entry to Java Entity

Suppose an LDAP server manages users under the `ou=people,dc=example,dc=org` branch. An entry can be represented in LDIF:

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
```

This entry consists of a **DN** locating the entry in the tree (Directory Information Tree — DIT), named/valued attributes, and a list of `objectClass` values determining the applicable schema rules.

In Java, we want to work with an object like `DirectoryPerson`, having fields `uid`, `commonName`, `surname`, and `email`. Spring LDAP's **Object-Directory Mapping (ODM)** converts between Java fields and LDAP attributes.

```mermaid
flowchart LR
    A["LDAP directory: entry with DN and attributes"] --> B["Spring LDAP ODM mapper"]
    B --> C["Java entity @Entry"]
    C --> D["Spring Data LDAP: LdapRepository"]
    C --> E["Spring LDAP: LdapTemplate"]
    D --> F["Service / business logic"]
    E --> F
```

**`@Entry` does not create a new LDAP schema.** The annotation only describes the type of entry managed by the Java class. **The directory server** remains responsible for validating the schema, DN, valid attributes, and permissions when writing data.

## 2. What Is `objectClass` and Why Must the Entity Declare Enough of Them?

`objectClass` is a multi-valued attribute of an LDAP entry. Its classes fall into three categories:

| Kind | Role | Examples |
| --- | --- | --- |
| `ABSTRACT` | Abstract class providing base characteristics for other classes | `top` |
| `STRUCTURAL` | Describes the primary object type, participates in DIT organization rules | `person`, `organizationalPerson`, `inetOrgPerson` |
| `AUXILIARY` | Adds attributes to a structural entry if allowed by the schema and DIT content rules | Auxiliary classes supported by the directory |

Each object class definition can specify:

- `SUP`: superclass from which rules are **inherited**.
- `MUST`: attributes that **must be present and valid**.
- `MAY`: attributes that are permitted but not required by the schema.
- Along with the OID, class name, and related rules.

According to RFC 4512, an object entry has **one structural class chain** with one most-specific class. For example:

```mermaid
flowchart TD
    A["top — ABSTRACT; MUST objectClass"] --> B["person — STRUCTURAL; MUST cn, sn"]
    B --> C["organizationalPerson — STRUCTURAL"]
    C --> D["inetOrgPerson — STRUCTURAL; MAY uid, mail, givenName..."]
```

The classes `person`, `organizationalPerson`, and `inetOrgPerson` do not conflict because they lie in the same inheritance chain. Conversely, combining `inetOrgPerson` and `organizationalUnit` as two independent structural classes on one entry violates the standard model.

### Required attributes of `inetOrgPerson`

| Attribute | Role | Per Standard Schema |
| --- | --- | --- |
| `objectClass` | Identifies the classes the entry belongs to | Required for every entry via `top` |
| `cn` | Common name | `MUST`, inherited from `person` |
| `sn` | Surname | `MUST`, inherited from `person` |
| `uid` | User identifier | `MAY` per `inetOrgPerson`; needed if using RDN `uid=...` |
| `mail` | Email | `MAY` per `inetOrgPerson` |
| `givenName` | Given name | `MAY` per `inetOrgPerson` |

Do not confuse **schema-required** with **business-required**. For instance, a company may require an email not to be blank even though `mail` is only `MAY` in RFC 2798. For an entry with RDN `uid=linh`, the `uid` attribute is also subject to naming rules, even though it is not a `MUST` specified by `inetOrgPerson`.

LDAP RFCs allow servers to automatically populate superclass information in some cases, but Spring LDAP ODM documentation recommends **declaring the object classes relevant to the fields the entity manages**. When creating a new entry with ODM, **only the object classes listed in `@Entry`** are used by the mapper. Therefore, an entity intended to manage `uid` and `mail` of `inetOrgPerson` should declare the full chain:

```java
@Entry(objectClasses = {
        "top", "person", "organizationalPerson", "inetOrgPerson"
})
```

Do not add classes merely to "allow" an arbitrary attribute. For attributes from an auxiliary class or custom schema, you must verify the class, its accompanying `MUST` attributes, combination rules, and directory ACLs.

Standard sources: [RFC 4512 — Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512.html), [RFC 4519 — Schema for User Applications](https://www.rfc-editor.org/rfc/rfc4519.html), [RFC 2798 — inetOrgPerson](https://www.rfc-editor.org/rfc/rfc2798.html).

## 3. Structure and Meaning of `@Entry`

`@Entry` belongs to package **`org.springframework.ldap.odm.annotations`**. It is used at the **class level**, with two main properties:

```java
@Entry(
    objectClasses = {"top", "person", "organizationalPerson", "inetOrgPerson"},
    base = "ou=people"
)
public class DirectoryPerson {
    // ...
}
```

| Property | Required? | Meaning |
| --- | --- | --- |
| `objectClasses` | **Yes** | List of object class names managed by the entity, used when ODM maps and creates entries |
| `base` | No; defaults to empty string | Root DN for entries of this class; appended to the DN computed from `@DnAttribute` when ODM creates/finds entries |

`@Entry.base` is a DN that can be written **relative** to the `ContextSource` base. For example:

```yaml
spring:
  ldap:
    urls: "ldap://localhost:389"
    base: "dc=example,dc=org"
    username: "${LDAP_BIND_DN}"
    password: "${LDAP_BIND_PASSWORD}"
```

If an entity has `@Entry(base="ou=people")` and the RDN is `uid=linh`, the target DN in the directory is:

```text
uid=linh,ou=people,dc=example,dc=org
|-- RDN --| | Entry base | | ContextSource base |
```

Do not include `dc=example,dc=org` again in `@Entry.base` when `ContextSource` already configures that suffix: if the base is duplicated, operations may search or create the wrong path.

`spring.ldap.urls` here is a local development example; real environments need configured endpoints, LDAPS/StartTLS, and certificate validation matching the directory. Environment variables holding passwords must not be committed or printed to logs.

### Choosing classes and base by entry type

| Java Entity | `@Entry.objectClasses` | `@Entry.base` | DN Example |
| --- | --- | --- | --- |
| `DirectoryPerson` | `top`, `person`, `organizationalPerson`, `inetOrgPerson` | `ou=people` | `uid=linh,ou=people,dc=example,dc=org` |
| `DirectoryGroup` | `top`, `groupOfNames` | `ou=groups` | `cn=developers,ou=groups,dc=example,dc=org` |
| `DirectoryUnit` | `top`, `organizationalUnit` | Depends on structure | `ou=people,dc=example,dc=org` |

`@Entry` does not create parent entries `ou=people` or `ou=groups`. **The parent DN must exist** if you want to create child entries.

## 4. Complete Entity Definition: `DirectoryPerson`

Below is an ODM entity that can read and write `inetOrgPerson` entries following the example above. Assume `ContextSource` is configured with base `dc=example,dc=org` and the `ou=people` subtree already exists.

```java
package com.example.directory.ldap;

import javax.naming.Name;

import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.DnAttribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;
import org.springframework.ldap.odm.annotations.Transient;

@Entry(
    base = "ou=people",
    objectClasses = {
        "top", "person", "organizationalPerson", "inetOrgPerson"
    }
)
public class DirectoryPerson {

    @Id
    private Name dn;

    // Use uid as RDN; index=0 is the component closest to Entry.base.
    @Attribute(name = "uid")
    @DnAttribute(value = "uid", index = 0)
    private String uid;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "sn")
    private String surname;

    @Attribute(name = "mail")
    private String email;

    // No displayText attribute in the LDAP schema.
    @Transient
    private String displayText;

    public DirectoryPerson() {}

    public DirectoryPerson(String uid, String commonName,
                           String surname, String email) {
        this.uid = uid;
        this.commonName = commonName;
        this.surname = surname;
        this.email = email;
    }

    public Name getDn() { return dn; }
    public void setDn(Name dn) { this.dn = dn; }

    public String getUid() { return uid; }
    public void setUid(String uid) { this.uid = uid; }

    public String getCommonName() { return commonName; }
    public void setCommonName(String commonName) {
        this.commonName = commonName;
    }

    public String getSurname() { return surname; }
    public void setSurname(String surname) {
        this.surname = surname;
    }

    public String getEmail() { return email; }
    public void setEmail(String email) {
        this.email = email;
    }

    public String getDisplayText() { return displayText; }
    public void setDisplayText(String displayText) {
        this.displayText = displayText;
    }
}
```

### Explanation of each annotation

| Annotation | Applied To | Meaning in This Example |
| --- | --- | --- |
| `@Entry` | Class | Declares the object classes and relative base DN |
| `@Id` | Field `Name dn` | Maps the **Distinguished Name**; required for ODM entities |
| `@DnAttribute(value="uid", index=0)` | Field `String uid` | Maps the `uid=...` RDN component; index enables ODM to compute the DN |
| `@Attribute(name="uid")` | Field `uid` | Stores the same value in the entry's `uid` attribute |
| `@Attribute(name="cn")` | Field `commonName` | Maps the Java field name to LDAP attribute `cn` |
| `@Attribute(name="sn")` | Field `surname` | Maps to the required `sn` attribute |
| `@Attribute(name="mail")` | Field `email` | Maps the optional `mail` attribute |
| `@Transient` | Field `displayText` | Prevents attempting to write an internal field to LDAP |

**Important import:** `@Id` here is `org.springframework.ldap.odm.annotations.Id`; do not use `jakarta.persistence.Id` or `org.springframework.data.annotation.Id`. LDAP ODM requires the DN to be an implementation of `javax.naming.Name`, unlike JPA's `Long` key.

**Why are both `@Attribute` and `@DnAttribute` present on `uid`?** `@DnAttribute` uses the value to build/read the name component in the DN; it **does not prevent the field from being mapped as an attribute**. `@Attribute` explicitly specifies the attribute name written by the entity as `uid`. If you want the field solely for computing the DN and **without its own attribute in the entry**, you can combine `@DnAttribute` with `@Transient` when permitted by the schema/naming rules, per the ODM documentation.

**Why is `@Transient` important?** According to Spring LDAP ODM, entity fields can be mapped by default using the field name itself even without `@Attribute`. If `displayText` is not annotated with `@Transient`, the mapper may try to write a `displayText` attribute disallowed by the schema and be rejected by the LDAP server.

### Watch out for mapping defaults

The Java field `surname` might not need `@Attribute` if the real LDAP field were also named `surname`. However, the standard name in this example is `sn`, so `@Attribute(name="sn")` is required. Similarly, `commonName` must map to `cn` and `email` to `mail`.

Do not treat `@Entry` as a complete data validation mechanism like Bean Validation. Checking `MUST`, string formatting, multi-valued values, attribute syntax, ACLs, and naming rules remains the responsibility of the server and business layer.

## 5. DN, RDN, and `@DnAttribute(index=...)`

An LDAP DN is written from the entry name up to parent names. When Spring LDAP computes DNs automatically, `@DnAttribute` can supply the name components.

With the entity above:

```java
@Entry(base = "ou=people", objectClasses = { /* ... */ })
public class DirectoryPerson {
    @Id
    private Name dn;

    @Attribute(name = "uid")
    @DnAttribute(value = "uid", index = 0)
    private String uid;
}
```

And the value `uid="linh"`, the DN computed relative to `ContextSource.base` is:

```text
uid=linh,ou=people
```

When combined with `dc=example,dc=org` from `ContextSource`, the entry has the full DN `uid=linh,ou=people,dc=example,dc=org`.

**`index` starts at 0 at the DN component closest to `@Entry.base`.** For example, if an entity has DN `uid=linh,ou=engineering,dc=example,dc=org` while `@Entry.base` is empty, ODM can define:

```java
@DnAttribute(value = "ou", index = 0)
private String department;

@DnAttribute(value = "uid", index = 1)
private String uid;
```

The indices represent the position of name components in the order Spring LDAP uses to compute the DN, **not the left-to-right index in the displayed DN string**. When `index` is specified, the API documents that the name in `value` may be ignored during index-based calculation; you should explicitly declare `@Attribute(name=...)` or `@Transient` to control attribute mapping alongside it.

Only use `@DnAttribute` on `String` fields; it does not replace the `Name dn` field annotated with `@Id`. If `index` is omitted, the mapper can still **read DN components**, but if you want **automatic DN calculation when creating/moving entries**, configure indices consistently across all `@DnAttribute` fields.

**Do not manually concatenate user input into a DN string.** When you need to build a DN manually, use `LdapNameBuilder` or the `Name`/`LdapName` API, especially when RDN values contain commas, plus signs, or characters requiring escaping.

## 6. Creating, Reading, and Updating Entries via ODM

Before trying the examples, you need:

- A test LDAP server with base `dc=example,dc=org` and OU `ou=people,dc=example,dc=org`;
- A schema supporting `inetOrgPerson`;
- A compatible `ContextSource`/`LdapTemplate`, with a bind identity having read/write permissions;
- Valid data: at least `cn` and `sn` per `person`, plus `uid` for the chosen RDN.

### Creating new entries with `LdapTemplate.create(entity)`

`LdapTemplate` has the ODM method `create(Object entry)`, distinct from low-level attribute manipulation methods. Service example:

```java
package com.example.directory.ldap;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.stereotype.Service;

@Service
public class DirectoryPersonService {

    private final LdapTemplate ldapTemplate;

    public DirectoryPersonService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void createPerson(String uid, String commonName,
                             String surname, String email) {
        if (uid == null || uid.isBlank() ||
                commonName == null || commonName.isBlank() ||
                surname == null || surname.isBlank()) {
            throw new IllegalArgumentException(
                    "uid, cn, and sn must have values");
        }

        DirectoryPerson person =
                new DirectoryPerson(uid, commonName, surname, email);

        // dn is initially null; @DnAttribute(index=0) + @Entry.base
        // supply the DN components for ODM to compute the new entry.
        ldapTemplate.create(person);
    }
}
```

Key points to understand:

1. When creating a new entity, the example leaves `dn` unassigned; ODM can compute the DN via `@DnAttribute(index=0)` and `@Entry.base`.
2. `@Entry.objectClasses` supplies the list of classes for the entry to be created.
3. The `cn` and `sn` fields must carry valid values; otherwise, the LDAP server may return `objectClassViolation`.
4. `@Transient` ensures the `displayText` field is not written to LDAP.
5. If the DN already exists, `create` does not automatically turn into an update; the application must handle duplicate DNs and concurrent requests.

When you want to construct the DN and attributes manually at a lower level, you can use `DirContextAdapter` with `LdapTemplate.bind(...)`, though you must explicitly set `objectClass`, required attributes, and the relative DN yourself.

### Reading entries via `LdapTemplate`

```java
import static org.springframework.ldap.query.LdapQueryBuilder.query;

import java.util.List;
import org.springframework.ldap.core.LdapTemplate;

public class DirectoryPersonLookup {
    private final LdapTemplate template;

    public DirectoryPersonLookup(LdapTemplate template) {
        this.template = template;
    }

    public List<DirectoryPerson> findByUid(String uid) {
        return template.find(
            query().base("ou=people")
                   .where("uid").is(uid),
            DirectoryPerson.class
        );
    }
}
```

`query().base("ou=people")` uses the `ContextSource` base; do not append `dc=example,dc=org` again. `where("uid").is(uid)` generates a safely escaped filter for the user **value**, avoiding string concatenation like `"(uid=" + uid + ")"` that causes LDAP filter injection.

If an entity has already been read from the directory, the `dn` field will hold the corresponding name; when updating that entry's attributes, you can use `ldapTemplate.update(entity)` via ODM. Do not modify `dn` or the RDN without accounting for impacts on the path and links from other entries.

### Using a Spring Data LDAP repository

Spring Data LDAP provides `LdapRepository<T>`, with a default ID type of `javax.naming.Name`:

```java
package com.example.directory.ldap;

import java.util.Optional;
import org.springframework.data.ldap.repository.LdapRepository;

public interface DirectoryPersonRepository
        extends LdapRepository<DirectoryPerson> {

    Optional<DirectoryPerson> findByUid(String uid);
}
```

Example usage in a service:

```java
Optional<DirectoryPerson> person = repository.findByUid("linh");
person.ifPresent(p -> System.out.println(p.getCommonName()));
```

Spring Data LDAP handles repository proxies and LDAP-appropriate CRUD, but **it is not JPA**: it does not natively support SQL joins, relational transactions, or `Pageable`/`Sort` pagination through the repository. When you need LDAP controls and complex filters, use `LdapTemplate`.

With `repository.save(entity)`, pay attention to how your Spring Data version detects **new/existing entities**. An entity with a non-null `dn` may be treated as an existing entry to update; do not set a DN manually and assume `save` will always create a new entry. If the intent is an **explicit create**, `ldapTemplate.create(entity)` is the explicit API.

## 7. Second Example: Defining an LDAP Group Entity

`@Entry` can describe different types of entries. A `groupOfNames` group has a schema requiring `cn` and **at least one `member`**:

```ldif
dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: developers
member: uid=linh,ou=people,dc=example,dc=org
```

Entity describing the group:

```java
import java.util.Set;
import javax.naming.Name;

import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.DnAttribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=groups",
    objectClasses = {"top", "groupOfNames"}
)
public class DirectoryGroup {

    @Id
    private Name dn;

    @Attribute(name = "cn")
    @DnAttribute(value = "cn", index = 0)
    private String name;

    @Attribute(name = "member")
    private Set<Name> members;

    public DirectoryGroup() {}

    public Name getDn() { return dn; }
    public void setDn(Name dn) { this.dn = dn; }

    public String getName() { return name; }
    public void setName(String name) { this.name = name; }

    public Set<Name> getMembers() { return members; }
    public void setMembers(Set<Name> members) { this.members = members; }
}
```

Spring LDAP ODM supports attribute values of type `javax.naming.Name`, which is useful when `member` holds user DNs. Unlike `inetOrgPerson`:

- `groupOfNames` uses its own structural class; do not add `person`, `organizationalPerson`, or `inetOrgPerson` to the group entity.
- `member` is `MUST` in the standard schema; an empty group without members will be rejected, unless the directory uses a different group type/schema that permits it.
- `ou=groups` must exist. Each member DN must be constructed and validated appropriately for the application environment.

An application can have multiple distinct entities for people, OUs, groups, and service accounts; **do not use a single catch-all `@Entry` containing every object class** to map everything.

## 8. Inspecting the Real Schema Before Choosing `objectClasses`

The examples use standard schemas. Real LDAP servers may add vendor-specific attributes or object classes, DIT content rules, naming restrictions, and ACLs. When working with an unfamiliar directory, gather:

1. **Actual DNs and objectClasses** of a sample entry.
2. **Superclasses** via `SUP` and applicable `MUST`/`MAY` attributes.
3. **Attribute names, syntax, multiplicity** (single-valued/multi-valued), and matching rules.
4. **Permitted auxiliary classes** and any resulting `MUST` attributes.
5. **Base DN/OU**, bind identity with read/write permissions, and secure connection mechanisms.

Many directories publish subschema information via the `subschemaSubentry` attribute. OpenLDAP client example on a test directory:

```bash
ldapsearch -x -H ldap://localhost:389 \
  -s base -b "" subschemaSubentry
```

If the server returns subschema DN `cn=Subschema`, you can try:

```bash
ldapsearch -x -H ldap://localhost:389 \
  -s base -b "cn=Subschema" objectClasses attributeTypes
```

The DN `cn=Subschema` is illustrative only and must be replaced with the **actual DN** from the server; binding and schema read permissions may be required. In production, prefer LDAPS/StartTLS with certificate verification. Active Directory or other directories have their own ways of publishing schemas and extensions; do not assume all products use the exact same subschema DN.

## 9. Diagnosing `@Entry` and Schema Errors

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| `IllegalStateException`/ODM mapping exception when creating entity | Missing `@Entry` or `@Id`, ID type is not `Name`, `@DnAttribute` misconfigured | Check imports, required annotations, and DN calculation |
| Repository fails to initialize | Entity lacks proper mapping, repository outside scan scope, or missing Spring Data LDAP starter | Check dependencies, package scan, `@EnableLdapRepositories` |
| `objectClassViolation (65)` on create | Missing `cn`/`sn`, incompatible classes, or disallowed attribute | Inspect schema `MUST`/`MAY` and actual objectClasses |
| `undefinedAttributeType (17)` | Default-mapped field resolved to an attribute that does not exist in schema | Use `@Transient` or the correct `@Attribute(name=...)` |
| `invalidAttributeSyntax (21)` | Value does not match the attribute's LDAP syntax | Verify type/syntax from subschema |
| `noSuchObject (32)` | Base DN or parent OU does not exist | Check `spring.ldap.base`, `@Entry.base`, and DN tree |
| `entryAlreadyExists (68)` | Creating an entry with a duplicate DN | Use explicit create/update workflows; handle concurrency |
| `insufficientAccessRights (50)` | Bind identity lacks permission to write DN/attributes | Check directory ACLs and bind identity |
| Duplicated suffix in DN | Both `@Entry.base` and `spring.ldap.base` specify `dc=example,dc=org` | Keep `@Entry.base` relative, avoid adding base twice |
| Incorrect mapping of `uid` or RDN | Wrong `@DnAttribute.index` position, wrong Java attribute name | Compare DN after create/read and verify index ordering from base outward |

Do not assume every error raised at the repository layer is a repository bug. The LDAP server will reject data that violates schema or ACLs even when Spring beans are wired properly. When troubleshooting, inspect the deepest `Caused by`, LDAP result code, and server response details.

### Two concrete bad examples

**Missing `sn`:**

```ldif
dn: uid=linh,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: linh
cn: Linh Nguyen
```

This entry is missing `sn`, which is `MUST` as required by `person`. The server may return `objectClassViolation (65)`. Fix by adding a valid `sn`, not by removing the `person` superclass.

**Inappropriate class declaration:**

```java
// Wrong if you want to write mail or inetOrgPerson attributes:
@Entry(objectClasses = {"top", "person"}, base = "ou=people")
public class DirectoryPerson {
    @Id private Name dn;
    @Attribute(name = "mail") private String email;
}
```

The standard `person` class does not allow `mail`. To manage `mail` from `inetOrgPerson`, declare the appropriate object class chain and include `cn`/`sn`. Do not arbitrarily add `@Attribute` expecting Java to alter the LDAP schema.

## 10. Testing Entity Reads/Writes in an Experimental Directory

Use an embedded LDAP server or a test directory with a known schema, pre-create the parent OU, and configure a bind identity with minimal write permissions. Valuable tests include:

1. **Read mapping accuracy:** an `inetOrgPerson` entry with `uid=linh` maps to `DirectoryPerson` with the expected `dn`, `commonName`, `surname`, and `email`.
2. **DN creation accuracy:** call `ldapTemplate.create(new DirectoryPerson("mai", ...))` and confirm the actual DN is `uid=mai,ou=people,dc=example,dc=org`.
3. **Missing `cn`/`sn`:** data is rejected by service validation or server schema; no partial entry is created.
4. **Missing `mail`:** entry remains valid under the standard `inetOrgPerson` schema.
5. **`@Transient` field:** `displayText` data is not written as an LDAP attribute.
6. **Duplicate DN or missing parent:** accurately identify code `68` or `32` and report a clear reason.
7. **Safe filter:** search for a user with a `uid` value containing special filter characters; the query does not expand conditions unexpectedly.
8. **Group class:** create a `groupOfNames` with `member`, verify the mapper reads member DNs.

You can use `ldapsearch` to verify after the operation:

```bash
ldapsearch -x \
  -H ldaps://ldap.example.org:636 \
  -D "cn=test-reader,ou=services,dc=example,dc=org" \
  -W \
  -b "uid=mai,ou=people,dc=example,dc=org" \
  -s base "(objectClass=*)" dn objectClass uid cn sn mail
```

Use an appropriate real hostname and test account; `-W` prompts for the password interactively. Against production directories, do not use dummy data or run write-failure experiments; perform experiments on a test directory over encrypted connections.

## 11. Self-Assessment Exercises

**Exercise 1.** Suppose `@Entry(objectClasses={"top","person"})` is used, but the entity wants to manage `mail`. What needs to change?  
**Suggested answer:** Choose an object class that permits `mail`, such as the chain `top`, `person`, `organizationalPerson`, `inetOrgPerson`, and ensure the entry has `cn` and `sn` per schema.

**Exercise 2.** Why is `@Id private Long id` like in JPA wrong for Spring LDAP ODM?  
**Answer:** `@Id` must be Spring LDAP ODM's annotation on a `javax.naming.Name` field holding the DN, not a numeric primary key.

**Exercise 3.** `spring.ldap.base` is `dc=example,dc=org`, `@Entry.base` is `ou=people`, and `@DnAttribute(value="uid", index=0)` has value `mai`. What is the full DN?  
**Answer:** `uid=mai,ou=people,dc=example,dc=org`.

**Exercise 4.** Why is `@Transient` important for computed fields like `displayText`?  
**Answer:** ODM may map fields by default using their name; `@Transient` prevents writing an attribute that does not belong to the schema.

**Exercise 5.** Is a `groupOfNames` without any `member` valid under the standard schema?  
**Answer:** No. `groupOfNames` has `MUST cn` and `member`; empty groups require checking a different object class or server policy.

## 12. Checklist When Defining an LDAP Entity

- [ ] Identified the **actual entry type** and inspected the `objectClass`/schema supported by the server.
- [ ] `@Entry` imported from `org.springframework.ldap.odm.annotations`, listing all classes relevant to the managed attributes.
- [ ] Valid structural class chain; do not combine two unrelated structural classes.
- [ ] Values provided for `MUST` attributes across the entire inheritance chain.
- [ ] `@Entry.base`, `@DnAttribute.index`, and `spring.ldap.base` combine to form the right DN without duplicating suffixes.
- [ ] `@Id` uses `javax.naming.Name` with the Spring LDAP ODM import.
- [ ] Java field names mapped to LDAP names via `@Attribute` when they differ; internal fields marked `@Transient`.
- [ ] `@DnAttribute` fields use `String`; understand they can both form the RDN and be written as attributes.
- [ ] Verified bind permissions, connection security, and filter/DN injection prevention.
- [ ] Tested create/find/update against a test directory and read back `objectClasses`, DN, and attributes after writing.

## References

- [Spring LDAP — Object-Directory Mapping (ODM)](https://docs.spring.io/spring-ldap/reference/odm.html)
- [Spring LDAP — API `@Entry`](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/odm/annotations/Entry.html)
- [Spring LDAP — API `@DnAttribute`](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/odm/annotations/DnAttribute.html)
- [Spring LDAP — API `@Id`](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/odm/annotations/Id.html)
- [Spring Data LDAP — Configuration, repository and Name ID](https://docs.spring.io/spring-data/ldap/reference/ldap/configuration.html)
- [Spring LDAP — Repositories](https://docs.spring.io/spring-ldap/reference/repositories.html)
- [RFC 4512 — LDAP Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512.html)
- [RFC 4519 — LDAP Schema for User Applications](https://www.rfc-editor.org/rfc/rfc4519.html)
- [RFC 2798 — inetOrgPerson](https://www.rfc-editor.org/rfc/rfc2798.html)
