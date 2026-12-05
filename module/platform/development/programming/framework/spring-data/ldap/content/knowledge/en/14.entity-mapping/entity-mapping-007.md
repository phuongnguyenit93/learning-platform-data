# Mapping DN Components with `@DnAttribute`

## 1. The Problem: Identity Information Lives in the DN, Not Just Attributes

In the **SPRING_DATA_LDAP** module, a Java entity is mapped to an LDAP entry via a Spring Data LDAP repository or Spring LDAP ODM. An entry is not identified by a numeric key like an SQL row, but by its **distinguished name (DN)**, for example:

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

The DN in this example states that the entry has relative name `uid=linh` and resides under the `ou=people,dc=example,dc=org` branch. Applications typically need all of:

- The full DN or relative DN to identify the entry for `findById`, `lookup`, `update`, or `delete`.
- The value of a **component** of the DN, such as `linh` from `uid=linh`, for display and business logic.
- The ability to **compute the DN automatically from Java fields** when creating a new entry, or determine the new path when a name-forming property changes.

Spring LDAP ODM's **`@DnAttribute`** annotation maps those DN components to `String` fields on an entity. It differs from `@Attribute` (which maps attribute values inside the entry) and from `@Id` (which holds the **entire DN** as a `javax.naming.Name`).

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish DN, RDN, attributes inside an entry, and attribute-value assertions in an RDN.
2. Correctly explain `@Entry.base`, `@Id`, `@Attribute`, `@DnAttribute`, and `@Transient`.
3. Map a DN component such as `uid` to a `String` field.
4. Understand `@DnAttribute(value=..., index=...)`, index ordering, and the conditions for ODM to compute DNs automatically.
5. Map multiple components such as `uid=linh,ou=engineering,...` without duplicating the base DN.
6. Avoid confusing "reading a value from the DN" with "reading an attribute from the LDAP server".
7. Analyze the risks of modifying DN-bound fields: rename, entry move, schema, ACLs, references, and concurrent updates.
8. Verify mappings with `LdapTemplate`, repositories, `ldapsearch`, and integration tests.

## 2. DN, RDN, and Name Components: Essential Concepts

LDAP organizes entries into a tree:

```text
dc=example,dc=org
└── ou=people
    ├── uid=linh
    ├── uid=an
    └── uid=minh
```

Linh's DN:

```text
uid=linh,ou=people,dc=example,dc=org
^^^^^^^^  ^^^^^^^^^  ^^^^^^^^^^^^^^^^^
entry RDN parent OU   naming context
```

- **DN** is the full hierarchical name string identifying an entry.
- **RDN** (*relative distinguished name*) is a single name component along the path, typically such as `uid=linh` or `ou=people`.
- **Attribute-value assertion (AVA)** is the attribute-type and value pair inside an RDN; `uid=linh` has type `uid` and value `linh`.
- **Base DN** is the root of an operation scope; Spring's `ContextSource` can prepend/append this base to relative DNs when communicating with the server.

### 2.1. Full DN vs. DN relative to ContextSource

Configuration example:

```yaml
spring:
  ldap:
    urls: ${LDAP_URL:ldaps://ldap.example.org:636}
    base: dc=example,dc=org
    username: ${LDAP_BIND_DN}
    password: ${LDAP_BIND_PASSWORD}
```

Then:

| Context | DN |
| --- | --- |
| Full DN on the LDAP server | `uid=linh,ou=people,dc=example,dc=org` |
| Relative DN passed to `LdapTemplate` when base is configured | `uid=linh,ou=people` |
| `@Entry(base="ou=people")` | Entry region relative to the `ContextSource` base |
| RDN closest to the entry | `uid=linh` |
| Value of RDN `uid` | `linh` |

If `dc=example,dc=org` is included **both in `ContextSource.base` and in the DN argument**, the connection may target the wrong path `...dc=example,dc=org,dc=example,dc=org`. `@DnAttribute` does not automatically fix a misconfigured base.

### 2.2. Values in the DN are not necessarily identical to read attributes

An entry may have RDN `uid=linh` and attribute `uid: linh`. Both involve attribute type `uid`, yet serve two roles:

```text
DN:  uid=linh,ou=people,dc=example,dc=org
      |
      +-- part of the name, used to identify in the tree

ENTRY ATTRIBUTE:
      uid: linh
      cn: Linh Nguyen
      sn: Nguyen
```

In a typical LDAP schema, the RDN's attribute-value must align with entry data and naming rules. However, regarding the **Java mapping mechanism**, `@DnAttribute` reads the value from the name; `@Attribute` reads the attribute returned by the server, subject to projections, schema, and read permissions.

Therefore, a field read from `@DnAttribute("uid")` can be populated from the DN even if the query does not fetch `uid` from `Attributes`. Do not conclude from this that the service account can read every attribute.

## 3. The ODM Annotation Suite and Each Annotation's Role

These annotations live in `org.springframework.ldap.odm.annotations`.

| Annotation | Placed On | Purpose | Type/Constraints |
| --- | --- | --- | --- |
| `@Entry` | Class | Declares `objectClasses` and entity `base` region. | Required for ODM entities. |
| `@Id` | Field | Holds the entry's DN. | Must be `javax.naming.Name` or a subtype. |
| `@DnAttribute` | Field | Extracts a DN component value; can participate in DN computation. | Field must be `String` per Javadoc. |
| `@Attribute` | Field | Maps a field to an LDAP attribute. | Specifies attribute name, optional syntax/type. |
| `@Transient` | Field | Does not map the field as an ordinary **LDAP attribute**. | Can combine with `@DnAttribute` for path-only fields. |

Conceptual example:

```java
@Entry(base = "ou=people",
       objectClasses = {"top", "person", "organizationalPerson", "inetOrgPerson"})
class DirectoryPerson {
    @Id
    private Name dn; // DN of the entire entry

    @DnAttribute(value = "uid", index = 0)
    @Attribute(name = "uid")
    private String uid; // RDN uid value, and also LDAP attribute uid

    @Attribute(name = "cn")
    private String fullName; // value from attribute cn in the entry
}
```

**Core distinction:** `@DnAttribute` is not a shorthand for `@Id`, nor does it replace `@Attribute` in all cases.

### 3.1. `@DnAttribute` takes `String`, `@Id` takes `Name`

Right:

```java
@Id
private Name dn;

@DnAttribute(value = "uid", index = 0)
private String uid;
```

Wrong:

```java
// WRONG: @DnAttribute does not support Name fields.
@DnAttribute(value = "uid", index = 0)
private Name uidPart;

// WRONG: ODM @Id does not use String as the DN type.
@Id
private String dn;
```

With `@DnAttribute`, the field value is the AVA content (for example `linh`), **not** the string `"uid=linh"` and not the full DN.

### 3.2. `@DnAttribute` also maps an LDAP attribute by default

Spring LDAP documentation explicitly notes that entity fields are mapped to LDAP attributes by field name **by default**. Adding `@DnAttribute` **does not automatically disable** this normal mapping.

```java
// Reads uid component from DN AND maps uid attribute in the entry.
@DnAttribute(value = "uid", index = 0)
@Attribute(name = "uid")
private String uid;

// Reads division from the ou component of the DN,
// but does NOT treat it as an entry attribute "division".
@DnAttribute(value = "ou", index = 0)
@Transient
private String division;
```

If the field named `division` lacks `@Transient`, ODM may attempt to map an entry attribute named `division` even though you only wanted the `ou=...` RDN. That can produce extraneous data or schema violations when writing. Conversely, for `uid`, if the entry needs to store the `uid` attribute, do not add `@Transient` without checking schema and intent.

## 4. Mapping a Single DN Component

Suppose each user resides directly under `ou=people`:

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

A Java 17 entity can be defined as follows:

```java
package com.example.directory;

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

    @DnAttribute(value = "uid", index = 0)
    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "sn")
    private String surname;

    @Attribute(name = "mail")
    private String email;

    public DirectoryPerson() {}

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
    public void setEmail(String email) { this.email = email; }
}
```

### 4.1. Why `index=0`?

`@Entry.base` fixes the `ou=people` location. **One** additional RDN outside the base is needed to form the user's DN:

```text
@Entry.base:    ou=people
@DnAttribute:  uid = linh, index = 0

Computed relative DN:
    uid=linh,ou=people

Full DN with ContextSource.base=dc=example,dc=org:
    uid=linh,ou=people,dc=example,dc=org
```

The index is used for **how ODM assembles DN components relative to `@Entry.base`**. A field with `index=0` is the first component attached closest to `@Entry.base` in the assembled chain; when there is only one RDN, this is the sole position needed.

### 4.2. Reading the entity with `LdapTemplate`

```java
import javax.naming.Name;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

Name personDn = LdapNameBuilder.newInstance("ou=people")
    .add("uid", "linh")
    .build();

DirectoryPerson person =
    ldapTemplate.findByDn(personDn, DirectoryPerson.class);

System.out.println(person.getUid()); // linh
System.out.println(person.getCommonName()); // Linh Nguyen
```

`findByDn` is Spring LDAP's ODM API: it reads the entry at the specified DN, maps it into a class with `@Entry`/`@Id`, and populates `uid` from the RDN according to `@DnAttribute`. If no entry exists at the DN or `objectClass` mismatches, results/errors must be handled per your Spring LDAP version's contract.

**Do not rely on this mapper for authorization:** repositories/ODM only map data, whereas the LDAP bind account and server ACLs decide which entries/attributes may be read.

## 5. `value` and `index` of `@DnAttribute`

The `@DnAttribute` Javadoc defines two elements:

```java
String value();          // required: attribute type name in the DN
int index() default -1;  // optional: 0-based position in the ODM-computed DN
```

### 5.1. `value` = name of the DN component

Example:

```java
@DnAttribute("uid")
private String uid;
```

For the DN `uid=linh,ou=people,dc=example,dc=org`, ODM can extract `linh` for the `uid` field by finding the RDN of type `uid`.

If `index` is omitted, its default value is `-1`. Using **only `value`** is useful when the main goal is **reading a component from an existing DN**.

### 5.2. `index` = position for automatic DN calculation

Example:

```java
@DnAttribute(value = "uid", index = 0)
private String uid;
```

The `index` value is used for **automatic DN calculation** in create/update/delete flows. According to the Javadoc, **every `@DnAttribute` field in the same entity must have an index specified** if you want the framework to compute the DN automatically from the components.

This differs from using `@DnAttribute("uid")` solely to read a value from a DN. Although Spring LDAP can read `uid` with the default index `-1`, you **should not rely on that to create a new entry with an inferred DN**.

### 5.3. Watch out for examples omitting `value`

In the current API, `value` is a **required element**, while `index` is optional. Therefore:

```java
// RIGHT: specify both value and index.
@DnAttribute(value = "uid", index = 1)
private String uid;

// DOES NOT COMPILE under current annotation Javadoc:
// @DnAttribute(index = 1)
// private String uid;
```

Some documentation examples explain index using shorthand `@DnAttribute(index=1)` for illustration. In real code, declare **`value` explicitly** matching the `@DnAttribute` signature in your dependency.

### 5.4. When `index` is present, components are selected by position

Spring LDAP documentation notes that when `index` is declared, **component selection for mapping is based on the index**, not solely by searching for the name in `value`. This is especially important if a DN has multiple RDNs, or repeats an RDN type.

Do not set `value="uid"` while pointing `index` at the `ou=engineering` RDN and expect the mapper to "pick the right uid automatically". Keep **value, Java field, RDN position, and actual RDN name** consistent for readability, and write integration tests to confirm the generated DN.

## 6. Mapping Multiple DN Components

Suppose employees are organized by department:

```text
dc=example,dc=org
└── ou=employees
    ├── ou=engineering
    │   ├── uid=linh
    │   └── uid=an
    └── ou=finance
        └── uid=minh
```

Linh's full DN is:

```text
uid=linh,ou=engineering,ou=employees,dc=example,dc=org
^^^^^^^^  ^^^^^^^^^^^^^^  ^^^^^^^^^^^^  ^^^^^^^^^^^^^^^^^
index=1      index=0       @Entry.base    ContextSource.base
```

Starting from `@Entry.base=ou=employees`, the RDN closest to the base is `ou=engineering` → `index=0`; the outermost RDN is `uid=linh` → `index=1`.

### 6.1. Entity with two `@DnAttribute` fields

```java
package com.example.directory;

import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.DnAttribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;
import org.springframework.ldap.odm.annotations.Transient;

@Entry(
    base = "ou=employees",
    objectClasses = {
        "top", "person", "organizationalPerson", "inetOrgPerson"
    }
)
public class DirectoryEmployee {
    @Id
    private Name dn;

    @DnAttribute(value = "ou", index = 0)
    @Transient
    private String division;

    @DnAttribute(value = "uid", index = 1)
    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "sn")
    private String surname;

    public DirectoryEmployee() {}

    public Name getDn() { return dn; }
    public void setDn(Name dn) { this.dn = dn; }
    public String getDivision() { return division; }
    public void setDivision(String division) {
        this.division = division;
    }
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
}
```

Why use `@Transient` for `division`?

`division` is used to extract the value of the `ou=engineering` RDN, **not** a `division` field on the `inetOrgPerson` entry. Without `@Transient`, ODM would by default attempt to map an LDAP attribute named `division`, which the entry's schema may not permit. Here `@Transient` prevents mapping as a regular attribute, while `@DnAttribute` still describes how to extract the value from the DN.

### 6.2. Simulating how the DN is assembled

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

Name relativeDn = LdapNameBuilder.newInstance("ou=employees")
    .add("ou", "engineering")
    .add("uid", "linh")
    .build();

System.out.println(relativeDn);
// uid=linh,ou=engineering,ou=employees
```

This shows **building the DN manually with the builder** to verify the RDN order in the entity; it is not an API you must call manually when ODM already computes the right DN. Actual results on entry creation also depend on `@Entry.base`, `ContextSource.base`, and whether all fields have indices.

### 6.3. Do not confuse `index` with left-to-right string position

| Component | ODM Index in Computed DN Portion | Position When Displaying DN |
| --- | --- | --- |
| `ou=engineering` | `0` | In the middle, immediately to the left of `@Entry.base`. |
| `uid=linh` | `1` | To the left of `ou=engineering`, closest to the entry. |
| `ou=employees` | Not part of `@DnAttribute` | Belongs to `@Entry.base`. |
| `dc=example,dc=org` | Not part of `@DnAttribute` | Belongs to `ContextSource.base`. |

This example follows the Spring LDAP mechanism described in the ODM documentation, where `index=0` is the first component added closest to `@Entry.base`, and higher indices extend the DN toward the entry.

## 7. Comparing `@DnAttribute` Index with JNDI's `getRdn(index)`

Java's `javax.naming.ldap.LdapName` and `Rdn` provide APIs to access DN components:

```java
import javax.naming.ldap.LdapName;

LdapName full = new LdapName(
    "uid=linh,ou=engineering,ou=employees,dc=example,dc=org"
);

System.out.println(full.getRdn(0)); // dc=org
System.out.println(full.getRdn(1)); // dc=example
System.out.println(full.getRdn(2)); // ou=employees
System.out.println(full.getRdn(3)); // ou=engineering
System.out.println(full.getRdn(4)); // uid=linh
```

**Note:** `LdapName.getRdn(int)` numbers RDNs across the **entire DN**, from **right to left**. In contrast, `@DnAttribute.index` applies to **the DN components ODM computes relative to `@Entry.base`**.

| DN Part | `LdapName.getRdn(i)` on Full DN | Example's `@DnAttribute.index` |
| --- | --- | --- |
| `dc=org` | 0 | Not involved. |
| `dc=example` | 1 | Not involved. |
| `ou=employees` | 2 | In `@Entry.base`. |
| `ou=engineering` | 3 | 0. |
| `uid=linh` | 4 | 1. |

Therefore, **do not take `getRdn(3)` directly and write `@DnAttribute(index=3)`**. The index must correspond to how your entity structures the DN components **beyond** the base.

## 8. `@DnAttribute` and `@Attribute` When Both Refer to `uid`

Example:

```java
@DnAttribute(value = "uid", index = 0)
@Attribute(name = "uid")
private String uid;
```

The `uid` field serves two roles:

1. Extracts `linh` from the DN's `uid=linh` RDN.
2. Represents the `uid` attribute that the entity maps/writes per the directory schema.

This does **not** mean the LDAP server will automatically "sync" any RDN change to the attribute in the way an application might expect. When changing `uid`, consider **Modify DN**, schema, delete-old-RDN rules, and framework mapping. Do not assume changing the field will produce a successful `RenameRequest` on every server.

### 8.1. Use `@Transient` when the field only describes tree position

```java
@DnAttribute(value = "ou", index = 0)
@Transient
private String division;
```

`division` is not necessarily an attribute inside the entry. This value comes from the **entry path**. Spring LDAP documentation illustrates combining `@DnAttribute` with `@Transient` for components such as company/OU names residing in the DN tree.

### 8.2. Losing read permission on an attribute does not mean losing the DN

Suppose an account has permission to find an entry but is not allowed to read `mail`. ODM can still resolve the DN and extract `uid` from the DN, while `mail` is missing or null. Therefore:

- Do not assume all data is present simply because `@DnAttribute` returns a value.
- Do not treat a null `@Attribute` as proof that the attribute does not exist; ACLs and projections can hide values.
- Do not expose sensitive DN/OU names in HTTP responses or logs if the user is not authorized to see them.

## 9. Computing the DN Automatically When Creating a New Entry

The strength of `@DnAttribute(index=...)` is allowing ODM to build the DN automatically when creating an entry from a Java object. Per Spring LDAP, when **every `@DnAttribute` has an index**, those values combine with `@Entry.base` to determine the DN for create/update/delete.

### 9.1. Example creating `DirectoryPerson` with one component

```java
DirectoryPerson person = new DirectoryPerson();
person.setUid("minh");
person.setCommonName("Minh Tran");
person.setSurname("Tran");
person.setEmail("minh@example.org");

ldapTemplate.create(person);
```

With `@Entry(base="ou=people")` and `@DnAttribute(value="uid",index=0)`, the expected DN of the new entry (relative to `ContextSource.base`) is:

```text
uid=minh,ou=people
```

Full DN:

```text
uid=minh,ou=people,dc=example,dc=org
```

For this example to work, the directory **must already contain** `ou=people`, and the bind account must have permission to create entries with the right object classes, `person`/`inetOrgPerson` schema, and required attributes. `@DnAttribute` only helps **determine the name**; it does not create parent OUs, bypass the schema, or grant write permissions.

### 9.2. Creating an entity with two components

```java
DirectoryEmployee employee = new DirectoryEmployee();
employee.setDivision("engineering");
employee.setUid("linh");
employee.setCommonName("Linh Nguyen");
employee.setSurname("Nguyen");

ldapTemplate.create(employee);
```

Expected DN:

```text
uid=linh,ou=engineering,ou=employees,dc=example,dc=org
```

If `ou=engineering,ou=employees,dc=example,dc=org` does not exist yet, the LDAP server typically returns `noSuchObject`. If `uid=linh` already exists at that exact DN, creation typically fails with `entryAlreadyExists`.

**Note:** this code is for a test directory only. In a real system, check UID uniqueness within the business scope, provisioning permissions, input validation, and protection against duplicate entry creation requests.

### 9.3. Case with incomplete indices

```java
@DnAttribute("uid")
private String uid;

@DnAttribute(value = "ou", index = 0)
@Transient
private String division;
```

This configuration has one `@DnAttribute` field **without an index**, so it **does not satisfy the all-indexed requirement** mentioned in the Javadoc for automatic DN calculation. It can still read components from existing DNs, but should not be relied upon for auto-compute in create/update/delete.

## 10. Querying with a Spring Data LDAP Repository

Repositories support CRUD operations with ODM entities:

```java
package com.example.directory;

import java.util.Optional;
import org.springframework.data.ldap.repository.LdapRepository;

public interface DirectoryPersonRepository
        extends LdapRepository<DirectoryPerson> {
    Optional<DirectoryPerson> findByUid(String uid);
}
```

Methods `findById`, `save`, and `delete` use DNs per the Spring Data LDAP and ODM contract. The default ID type of `LdapRepository<T>` is `javax.naming.Name`, not `Long`.

### 10.1. Querying by UID is not the same as reading by DN

```java
Optional<DirectoryPerson> found =
    repository.findByUid("linh");
```

`findByUid` executes a query on the **LDAP `uid` attribute**, depending on filter and search base. It is not directly equivalent to reading the single entry at `uid=linh,ou=people`.

If a UID appears in multiple OUs, a subtree-wide search can return multiple results. For an entity with multiple DN components like `DirectoryEmployee`, additionally specify the division/OU or pick a narrower search base:

```java
import static org.springframework.ldap.query.LdapQueryBuilder.query;

DirectoryEmployee person = ldapTemplate.findOne(
    query()
        .base("ou=engineering,ou=employees")
        .where("uid").is("linh"),
    DirectoryEmployee.class
);
```

`LdapQueryBuilder` escapes filter values per LDAP rules; do not concatenate raw input into `"(uid=" + uid + ")"`. If you need to read by a known DN, use `findByDn`/`findById` and build the DN with `LdapNameBuilder`.

### 10.2. Example looking up directly by `Name`

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

Name dn = LdapNameBuilder.newInstance("ou=employees")
    .add("ou", "engineering")
    .add("uid", "linh")
    .build();

DirectoryEmployee employee =
    ldapTemplate.findByDn(dn, DirectoryEmployee.class);
```

Here `dn` does **not** include `dc=example,dc=org` because `ContextSource` already has the base. Alignment between `@Entry.base`, `ContextSource.base`, and the actual directory must be verified during integration.

## 11. Changing `@DnAttribute` Can Mean Rename/Move, Not Just Editing a Field

Suppose the initial entity is:

```text
uid=linh,ou=engineering,ou=employees,dc=example,dc=org
```

If in the Java object:

```java
employee.setUid("linh2");
```

the desired DN changes to:

```text
uid=linh2,ou=engineering,ou=employees,dc=example,dc=org
```

If changing:

```java
employee.setDivision("finance");
```

the desired DN is:

```text
uid=linh,ou=finance,ou=employees,dc=example,dc=org
```

This is not merely a `ModifyRequest` changing `uid` or `ou` on the entry. Moving or renaming an entry uses **Modify DN**/rename semantics and can be constrained by parent OUs, ACLs, schemas, and server topology.

Spring LDAP documentation states that when `@DnAttribute` components are indexed, ODM can compute the DN on update and **handle moving the entry** if a DN-component value changes. In project code, verify the exact behavior of your Spring LDAP/Spring Data LDAP version and real server; do not infer from that statement that every `repository.save(...)` will reliably handle a complex move workflow.

### 11.1. What can go wrong during a move?

| Risk | Why It Can Happen | Mitigation |
| --- | --- | --- |
| Target OU does not exist | New parent DN is missing. | Provision the OU via workflow before moving. |
| Target entry already exists | Duplicate DN/RDN. | Check uniqueness and handle conflicts. |
| Bind principal lacks Modify DN permission | Read/Modify attribute permissions do not include rename/move. | Grant ACLs per OU/entry; do not default to admin. |
| `@Id dn` and DN fields out of sync | Updating fields outside an identity workflow. | Define a clear DN source and refresh the entity after the operation. |
| Group `member` still points to old DN | LDAP server/product does not guarantee updating references everywhere. | Have a plan to update/reconcile references. |
| Other clients still use old DN | Rename invalidates the old path. | Plan transitions and notify downstream consumers. |
| RDN change violates schema | Naming attribute missing/invalid. | Check `objectClass`, RDN/AVA, and naming rules. |
| Moving across naming contexts/servers | May require a different workflow; not all servers support it. | Check topology/referrals and server capabilities. |

### 11.2. When explicit rename control is needed

Spring LDAP provides `LdapTemplate.rename(...)` taking old/new DNs:

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

Name oldDn = LdapNameBuilder.newInstance("ou=people")
    .add("uid", "linh")
    .build();

Name newDn = LdapNameBuilder.newInstance("ou=people")
    .add("uid", "linh2")
    .build();

ldapTemplate.rename(oldDn, newDn);
```

This is only an example of **renaming an RDN on a test directory**, not a recommendation to rename production user UIDs. Verify how the server handles old RDN values, group references, and ACL policies. If business logic also needs to edit other attributes, those may be **separate operations**, without default ACID transactions spanning multiple requests.

### 11.3. Avoid changing identity just to edit content

If a user only changes their display name, update `cn`/`displayName` (per schema) and **do not** rename `uid`/DN by default. Use a relatively stable identifier for the RDN whenever possible; the blast radius of a rename is usually far greater than updating an attribute.

## 12. DN Escaping and LDAP Filter Escaping Differ

User names or OUs may contain commas, plus signs, equals signs, backslashes, and characters that must be escaped in DN representations.

### 12.1. Use `LdapNameBuilder` instead of string concatenation

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

String uid = "linh,dev";

Name dn = LdapNameBuilder.newInstance("ou=people")
    .add("uid", uid)
    .build();

System.out.println(dn);
// uid=linh\,dev,ou=people
```

If concatenated manually:

```java
// WRONG: input containing a comma can be interpreted as adding another RDN.
String unsafeDn = "uid=" + uid + ",ou=people";
```

Avoid escaping multiple times manually when combining `LdapNameBuilder`, `LdapName`, and Spring LDAP APIs; pass `Name` objects throughout to avoid **double escaping**. A `Name`'s string representation may be normalized differently from input, yet must represent the **same DN**.

### 12.2. Filter builders solve a different problem

```java
import static org.springframework.ldap.query.LdapQueryBuilder.query;

var ldapQuery = query()
    .base("ou=people")
    .where("uid").is(userInput);
```

`LdapQueryBuilder` escapes **LDAP filter values** per RFC 4515; `LdapNameBuilder` escapes **DNs/RDNs** per RFC 4514. The two syntaxes are not interchangeable. Never use filter-escaped output to construct an RDN.

### 12.3. Do not trust DNs or OUs supplied by HTTP clients

Avoid APIs that allow:

```text
POST /directory/entries
{"dn":"uid=someone,ou=admins,dc=example,dc=org", ...}
```

If business logic only creates users under `ou=people`, the service must construct the DN from an **approved base/OU**, validate the UID, and enforce ACLs. Do not let HTTP users arbitrarily choose folders, RDNs, or `objectClass` fields. `@DnAttribute` is a mapping tool, **not** an authorization mechanism.

## 13. `@DnAttribute` and the LDAP Schema

The LDAP schema determines which attributes an entry may have, which are `MUST`/`MAY`, and which attribute types are `SINGLE-VALUE`.

For example, `inetOrgPerson` inherits from `organizationalPerson` and `person`. A standard entry includes the required `objectClass` values and must satisfy `person`'s mandatory attributes such as `cn` and `sn`.

| Context | Rule to Remember |
| --- | --- |
| `@DnAttribute("uid")` | Only describes how to map the DN; does not define the schema of `uid`. |
| `@Attribute(name="uid")` | Maps the entry's `uid` attribute; the server still validates syntax/schema. |
| `@Entry(objectClasses=...)` | Declares classes ODM uses for the entity; must match the entry on the server. |
| `@Transient` on `division` | Prevents writing a business attribute `division` just because it appears in the DN path. |
| Changing `uid`/`cn` in the RDN | May require Modify DN; must respect naming schemas and RDN handling on the server. |
| Changing `ou` in the path | May be a move to another parent OU; does not create the parent automatically. |

### 13.1. One RDN with multiple AVAs is not the same as multiple RDNs

Example:

```text
cn=Linh Nguyen+uid=linh,ou=people,dc=example,dc=org
^^^^^^^^^^^^^^^^^^^^^^  ^^^^^^^^^  ^^^^^^^^^^^^^^^^^
       ONE RDN          parent RDN  naming context
    with two AVAs
```

`cn=Linh Nguyen+uid=linh` has **two AVAs inside a single RDN**, unlike:

```text
uid=linh,ou=engineering,ou=employees,dc=example,dc=org
^^^^^^^^  ^^^^^^^^^^^^^^  ^^^^^^^^^^^^  ^^^^^^^^^^^^^^^^^
  RDN 1       RDN 2         RDN 3          root part
```

`@DnAttribute.index` expresses **the RDN position in the computed DN path**, not the position of individual AVAs within a multi-valued RDN. For DNs with multi-valued RDNs or custom naming rules, evaluate ODM's limitations, use `javax.naming.ldap.LdapName`/`Rdn`, and write a dedicated mapper if ODM cannot represent them accurately.

## 14. Inspecting Directly with `ldapsearch`

Before suspecting ODM is wrong, inspect the **actual DN** and entry attributes in a test directory.

```bash
ldapsearch -LLL -x \
  -H "ldaps://ldap.example.org:636" \
  -D "uid=svc-reader,ou=service-accounts,dc=example,dc=org" -W \
  -b "uid=linh,ou=people,dc=example,dc=org" \
  -s base "(objectClass=*)" \
  dn objectClass uid cn sn mail
```

This command uses the **full DN** in `ldapsearch -b` because the CLI connects directly to the server, unlike `LdapTemplate` configured with `ContextSource.base`.

With a multi-OU structure:

```bash
ldapsearch -LLL -x \
  -H "ldaps://ldap.example.org:636" \
  -D "uid=svc-reader,ou=service-accounts,dc=example,dc=org" -W \
  -b "uid=linh,ou=engineering,ou=employees,dc=example,dc=org" \
  -s base "(objectClass=*)" \
  dn uid cn sn
```

Cross-check:

1. Does the returned DN match `uid=...` and the OUs as designed?
2. Does `@Entry.base` match the corresponding suffix?
3. Is `@DnAttribute.index` numbered according to the RDNs **outside the base**?
4. Does `@Id` use type `Name` and is the ODM bean initialized properly?
5. Do the `objectClass` values on the server match `@Entry.objectClasses`?
6. Does the bind account have search/read permissions on the entry and attributes?

Do not use production admin binds to "fix" mapping errors. If read access is restricted, verify using an authorized test account against a test directory.

## 15. Integration Tests Verifying `@DnAttribute`

Unit tests can verify how a builder constructs a DN, but **do not prove** real ODM maps properly against the LDAP server's schema, permissions, and base DN. Add integration tests against a test directory with concrete fixtures.

### 15.1. Fixture data

Test directory:

```text
dc=example,dc=org
├── ou=people
│   └── uid=linh
└── ou=employees
    ├── ou=engineering
    │   └── uid=an
    └── ou=finance
```

A fixture for `DirectoryEmployee`:

```ldif
dn: uid=an,ou=engineering,ou=employees,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an
cn: An Tran
sn: Tran
```

Do not use a production directory or real user data to test creates/renames. Use only a test tree and a least-privilege service account.

### 15.2. Test reading values from the DN

```java
package com.example.directory;

import static org.assertj.core.api.Assertions.assertThat;

import javax.naming.Name;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

@SpringBootTest
class DnAttributeMappingIT {

    @Autowired
    private LdapTemplate ldap;

    @Test
    void mapsUidAndDivisionFromDistinguishedName() {
        Name dn = LdapNameBuilder.newInstance("ou=employees")
            .add("ou", "engineering")
            .add("uid", "an")
            .build();

        DirectoryEmployee employee =
            ldap.findByDn(dn, DirectoryEmployee.class);

        assertThat(employee).isNotNull();
        assertThat(employee.getDn()).isNotNull();
        assertThat(employee.getUid()).isEqualTo("an");
        assertThat(employee.getDivision()).isEqualTo("engineering");
        assertThat(employee.getCommonName()).isEqualTo("An Tran");
        assertThat(employee.getSurname()).isEqualTo("Tran");
    }
}
```

This test assumes the test profile configures `ContextSource.base=dc=example,dc=org` and the directory already contains the entry. Execute against an appropriate LDAP server before treating it as acceptance criteria; the lesson code was **not built/executed** during authoring.

### 15.3. Test automatic DN computation on create

To test creation, generate a random UID under a fixed test OU, call `ldapTemplate.create(entity)`, and look it up by the expected DN:

```java
import java.util.UUID;
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

String uid = "lab" + UUID.randomUUID()
    .toString().replace("-", "").substring(0, 10);

DirectoryPerson person = new DirectoryPerson();
person.setUid(uid);
person.setCommonName("Test " + uid);
person.setSurname("Test");

Name expectedDn = LdapNameBuilder.newInstance("ou=people")
    .add("uid", uid)
    .build();

boolean created = false;
try {
    ldapTemplate.create(person);
    created = true;
    DirectoryPerson loaded =
        ldapTemplate.findByDn(expectedDn, DirectoryPerson.class);
    // assert loaded != null, loaded.getUid().equals(uid)
} finally {
    if (created) {
        ldapTemplate.unbind(expectedDn);
    }
}
```

This is an **illustrative snippet inside a test method**, not a standalone Java class. The test requires an account permitted to create/delete entries in `ou=people`, a valid schema, and an existing parent OU. If cleanup fails due to network errors, leftover fixtures may remain; CI environments need dedicated test-data cleanup.

### 15.4. Key test matrix

| Test Case | Expectation |
| --- | --- |
| `@DnAttribute("uid")` with single-component DN | Extracts `linh` accurately from RDN. |
| `@Id Name` | Holds the DN identity of the read entry. |
| `@Attribute(name="cn")` | Reads the `cn` LDAP attribute value when permitted. |
| `@DnAttribute(value="ou",index=0) @Transient` | Extracts `division` from DN without mapping a `division` LDAP attribute. |
| `uid index=1`, `ou index=0` | Maps `uid=an,ou=engineering,...` accurately. |
| Create with all indexed fields | DN computed from fields + `@Entry.base`. |
| Missing one `index` | Do not rely on auto-compute; evaluate framework errors/contract. |
| Wrong index order | Test must catch wrong DN or mapping failure. |
| UID containing a comma | Builder/ODM handles RDN escaping per contract. |
| Parent OU does not exist | Server rejects entry creation; does not silently create parent. |
| Changing UID/OU | Must verify rename/move and downstream references. |
| Read-only bind account | Cannot create/delete/rename even when mapping is valid. |
| DN outside `ContextSource.base` | Not treated as a valid entry within service scope. |
| Schema missing required attribute | Create/update rejected by server. |

## 16. Common Errors

| Symptom | Possible Cause | How to Handle |
| --- | --- | --- |
| Entity returns `uid=null` | Missing `@DnAttribute` or DN/RDN mismatch. | Check RDN name, String type, and mapping. |
| `@DnAttribute(index=0)` does not compile | Missing required `value` element in annotation. | Use `@DnAttribute(value="uid",index=0)`. |
| Auto-computed DN puts components in wrong order | Swapped `index=0`/`index=1` or misunderstood base. | Draw the tree and count order from `@Entry.base`. |
| DN repeats `dc=example,dc=org` | Passed full DN into an API already using `ContextSource.base`. | Use relative DNs per contract. |
| Entry creation fails with `noSuchObject` | Parent OU does not exist or wrong DN. | Check actual tree and OU. |
| Entry creation fails with `entryAlreadyExists` | Duplicate target DN. | Check naming/uniqueness; do not overwrite blindly. |
| Updating `division` creates unwanted attribute | Missing `@Transient` on a field meant only as a DN component. | Combine `@DnAttribute` with `@Transient` properly. |
| `findByUid` returns multiple entries | UID is not unique across the whole subtree. | Narrow search base or look up by DN including division. |
| Changed `uid` but groups still point to old name | DN changes may not update DN-valued refs. | Design controlled reconciliation/migration. |
| `NoPermissionException` | Bind account lacks read/write/rename permissions. | Check ACLs per OU/entry; do not default to admin. |
| `SchemaViolationException` | Invalid `objectClass`, naming attribute, or mandatory field. | Check schema before retrying. |
| `CommunicationException` | TLS, DNS, timeout, directory unavailable. | Check connectivity; do not treat as user-not-found. |
| UID containing comma breaks DN | Manual DN string concatenation. | Use `LdapNameBuilder`/`LdapName`. |

### 16.1. Step-by-step diagnostic order

1. Inspect the fixture's full DN using `ldapsearch -s base`.
2. Identify `ContextSource.base` and `@Entry.base`.
3. Match **the RDNs outside the base** against `@DnAttribute.index`.
4. Check `value`, Java type `String`, and `@Id Name`.
5. Check `@Attribute`/`@Transient` to avoid unintended attribute writes.
6. Verify `objectClass`/schema and bind account permissions.
7. Test reading with `LdapTemplate.findByDn` in a test directory.
8. Only after reads succeed, test create/update/rename on test fixtures with cleanup.

## 17. Security and Design Principles

### 17.1. Do not let callers specify arbitrary OUs

`@DnAttribute` can make the `division` field **part of the entry's location**. If an HTTP client is allowed to set `division="admins"` and the application uses an admin bind, code could create or move entries into sensitive areas. To prevent this:

- Enforce an OU allowlist based on business rules and caller permissions.
- Reject client-supplied full DNs if the use case does not require them.
- Restrict the LDAP bind account by subtree/entry/operation; API validation does not replace ACLs.
- Separate profile read permissions from **Modify DN** permissions.
- Audit create/rename/move operations by request ID and authenticated actor.

### 17.2. Keep DNs and personal data out of public logs

DNs can reveal UIDs, groups, departments, or organizational structure. During diagnostics, log carefully under data-minimization principles, avoiding secrets, sensitive full DNs, or raw LDAP diagnostic messages.

### 17.3. TLS, truststore, and referrals

Use LDAPS/StartTLS with certificate and hostname verification. If the directory uses referrals or queries multiple servers, separately verify TLS, truststores, and credentials on referred endpoints. `@DnAttribute` does not resolve referral policies or mappings across different naming contexts.

## 18. Practice Exercises

1. Given DN `uid=linh,ou=people,dc=example,dc=org` and `@Entry.base="ou=people"`. Write the appropriate `@DnAttribute` to map `uid`, and explain how `@Id` differs.
2. Why can `@DnAttribute("uid")` read `linh` yet fail the requirement for ODM to auto-compute the DN when creating an entry?
3. Given DN `uid=an,ou=engineering,ou=employees,dc=example,dc=org`. Fill in `index` for `uid` and `division` if `@Entry.base="ou=employees"`. Draw the component order diagram.
4. A `division` field only appears in `ou=engineering` of the DN, not as an LDAP attribute. Which annotation should combine with `@DnAttribute` to avoid writing a `division` attribute?
5. Given a Java `LdapName` for the DN above. List `getRdn(0..4)` and distinguish them from `@DnAttribute.index`.
6. An entity has `@Id private String dn` and `@DnAttribute private Name uid`. Point out the two data type errors and fix them.
7. Write a Spring Data LDAP repository method to find users by `uid`; explain why you must not assume `findByUid` always returns a single entry when multiple OUs exist.
8. Use `LdapNameBuilder` to construct a DN with UID `"linh,dev"`. Why is string concatenation `"uid=" + uid` unsafe?
9. Create an integration test that reads a user at `uid=an,ou=engineering,ou=employees` and asserts `uid` and `division` are mapped accurately.
10. Design a test that creates an entry with `index=0` and `index=1`, looks it up by the expected DN, and cleans up the fixture safely.
11. When changing `division=engineering` to `finance`, what steps beyond editing a single attribute might be needed? Analyze ACLs, parent OUs, group refs, and server topology.
12. Explain why `@Transient` on a DN-used field does not mean the field is completely ignored when parsing `@DnAttribute`.

### Checklist

- [ ] Understand LDAP DN, RDN, and AVA.
- [ ] `@Id` uses `Name`; `@DnAttribute` uses `String`.
- [ ] Declare `value` of `@DnAttribute` matching the target component.
- [ ] When auto-computing DNs, all `@DnAttribute` fields have appropriate `index` values.
- [ ] Understand `index=0` is closest to `@Entry.base` and higher indices expand leftward.
- [ ] Distinguish `@Entry.base` from `ContextSource.base` to avoid duplicating the base.
- [ ] Use `@Transient` if the field only describes the path, not an LDAP attribute.
- [ ] Do not confuse DN mapping with `@Attribute`/LDAP search filters.
- [ ] Use `LdapNameBuilder` and `LdapQueryBuilder` for safe escaping.
- [ ] Verify schema, read/create/Modify DN permissions, and target OU existence.
- [ ] Have integration tests for single/multi-RDN mapping, create, and rename/move.
- [ ] Do not change production user DNs like a routine attribute update.

## 19. References

- [Spring LDAP — Object-Directory Mapping](https://docs.spring.io/spring-ldap/reference/odm.html): `@Entry`, `@Id`, `@DnAttribute`, `@Attribute`, `@Transient`, auto-compute DN, and moving entities.
- [Spring LDAP Javadoc — DnAttribute](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/odm/annotations/DnAttribute.html): required `value`, default `index` `-1`, and the all-indexed requirement for automatic DN calculation.
- [Spring Data LDAP — Usage](https://docs.spring.io/spring-data/ldap/reference/ldap/usage.html): repositories and ODM entities.
- [Spring Data LDAP — Configuration](https://docs.spring.io/spring-data/ldap/reference/ldap/configuration.html): `@EnableLdapRepositories`, `LdapRepository<T>`, and `Name` ID type.
- [Spring LDAP — LdapTemplate API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/LdapTemplate.html): `findByDn`, `findOne`, `create`, `update`, `rename`.
- [Java SE 17 — LdapName](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/ldap/LdapName.html): JNDI RDN numbering, `getRdn`, and DN parsing.
- [Java SE 17 — Rdn](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/ldap/Rdn.html): AVAs and multi-valued RDNs.
- [RFC 4514 — LDAP Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514): DN representation and escaping.
- [RFC 4512 — LDAP Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512): entries, DNs, schemas, and naming rules.
- [RFC 4511 — LDAP Protocol](https://www.rfc-editor.org/rfc/rfc4511): Search, Modify DN, Bind, and LDAP result codes.
- [RFC 4515 — LDAP Search Filter Syntax](https://www.rfc-editor.org/rfc/rfc4515): filter escaping vs. DN escaping.
