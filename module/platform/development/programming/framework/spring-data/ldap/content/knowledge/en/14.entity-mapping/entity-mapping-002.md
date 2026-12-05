# Choosing the Right ODM Annotations in `org.springframework.ldap.odm.annotations`

In **Spring Data LDAP**, a directory service entry is represented as a Java object through Spring LDAP's **Object-Directory Mapping (ODM)**. To read, search, and update data using `LdapRepository` or `LdapTemplate`, developers must accurately declare the **entry type**, **identifying DN**, **LDAP attributes**, and fields used only within the application.

These annotations have names similar to those in JPA or Spring Data in general, but carry LDAP-specific semantics. Choosing the wrong annotation can prevent the repository from recognizing the entity, build an incorrect DN, write to the wrong attribute, or send schema-incompatible data to the directory.

After this lesson, you will be able to:

- Determine when to use `@Entry`, `@Id`, `@Attribute`, `@DnAttribute`, and `@Transient`.
- Distinguish between **DN/RDN** mapping and entry **attribute value** mapping.
- Understand default field mapping, `@Attribute(readonly = true)`, multi-valued attributes, and binary types.
- Build an entity for Spring Data LDAP repositories, avoiding confusion with annotations from JPA/Spring Data Commons.
- Recognize errors when schema, `objectClass`, search base, or DN information mismatches, and test the entity against a real directory.

## 1. Where Does ODM Sit in Spring Data LDAP?

Suppose the directory has the following entry:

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
```

`dn` identifies the entry's position in the **DIT (Directory Information Tree)**. `objectClass` declares the schema classes the entry conforms to; attributes like `uid`, `cn`, `sn`, `mail` are the entry's actual data. When the application calls `LdapTemplate` to search for an entry or a `LdapRepository` method to read an object, Spring LDAP must know which Java field corresponds to each of these components.

```text
Directory (LDAP)                           Java (Spring LDAP ODM)
-----------------------------------        ---------------------------------
dn: uid=lan,ou=people,...          <----->  @Id Name dn
RDN: uid=lan                       <----->  @DnAttribute("uid") String uid
objectClass: inetOrgPerson, ...    <----->  @Entry(objectClasses={...})
cn: Nguyen Thi Lan                 <----->  @Attribute(name="cn") String fullName
mail: lan@example.org             <----->  @Attribute(name="mail") Set<String> mails
                                           @Transient String displayLabel (not stored)
```

ODM differs from ORM for relational databases: **LDAP has no tables or auto-incrementing numeric primary keys**. Entries are identified by **DN**; a relative name **RDN** (for example `uid=lan`) is only one part of the DN. The LDAP schema also determines which attributes can appear on an entry and the format of their values.

## 2. Five Annotations in `org.springframework.ldap.odm.annotations`

These are the core mapping annotations of Spring LDAP ODM. `@Entry` and `@Id` are required for an ODM-managed class; the remaining annotations are used when field mapping needs adjustment.

| Annotation | Placed On | When to Use | Common Pitfalls |
| --- | --- | --- | --- |
| `@Entry` | Class | Declare LDAP `objectClass` values and relative base DN for the entry type | Not JPA's `@Entity`; `objectClasses` must match the schema |
| `@Id` | Field of type `javax.naming.Name` | Store the **DN** of the entire entry | Not `String uid`, not `org.springframework.data.annotation.Id` |
| `@Attribute` | Field | Specify an LDAP attribute name different from the Java name, or declare binary, syntax, readonly | Many fields are still mapped by default name even without `@Attribute` |
| `@DnAttribute` | Field of type `String` | Extract an RDN value from the DN; depending on `index`, allows building the DN from fields | Does not automatically exclude the field from LDAP attribute mapping |
| `@Transient` | Field | Do not read/write the field as an LDAP attribute | Can be combined with `@DnAttribute` to only extract values from the DN |

Important imports:

```java
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.DnAttribute;
import org.springframework.ldap.odm.annotations.Transient;
```

The package name is `org.springframework.ldap.odm.annotations`, even when the application is using **Spring Data LDAP repositories**. Annotations from `jakarta.persistence` or `org.springframework.data.annotation` cannot replace Spring LDAP's ODM mapping mechanism.

## 3. `@Entry`: Declaring Entry Type and Root Subtree

```java
@Entry(
    base = "ou=people",
    objectClasses = { "top", "person", "organizationalPerson", "inetOrgPerson" }
)
public class Person {
    // ODM fields...
}
```

`@Entry` is placed on the Java class and has two main elements:

- **`objectClasses` (required):** list of LDAP object classes for the mapped entry. Choose the actual classes needed for the attributes managed by the entity, including relevant superclasses. When **creating** a new entry, ODM uses the declared list to write `objectClass`; therefore, missing classes in the list can cause schema errors or misrepresent the entity.
- **`base` (optional, empty by default):** the DN of the root branch for this entity type. For example, `ou=people` is normally interpreted relative to the base DN configured in `ContextSource` (such as `dc=example,dc=org`).

**`base` is not the user's own RDN.** With `@Entry(base = "ou=people")`, Lan's DN still needs the `uid=lan` part to form `uid=lan,ou=people,...`.

`objectClass` is not merely an arbitrary label. The schema of `inetOrgPerson` inherits from `organizationalPerson` and `person`; the example above declares the full set of classes appearing in the entry. Attaching an attribute not permitted by the declared classes can cause the server to reject `create`/`update` operations. Check the directory schema before selecting classes, especially with custom enterprise schemas.

## 4. `@Id`: Mapping the DN, Not a Regular Attribute

```java
@Id
private Name dn;
```

`@Id` identifies the field carrying the entry's **Distinguished Name** and must be applied to type `javax.naming.Name` (such as an `LdapName` object). For example:

```text
Lan's DN:
uid=lan,ou=people,dc=example,dc=org

Lan's RDN:
uid=lan

uid attribute value:
lan
```

These three values are different. `uid` is commonly chosen as the RDN, but `uid=lan` can appear under different OUs; the **full DN** is what identifies the entry's location in the DIT.

### Choosing the right `@Id` when writing a repository

```java
import javax.naming.Name;
import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository extends LdapRepository<Person> {
    // Add search methods as needed.
}
```

Spring Data LDAP's `LdapRepository` has **one entity type parameter**; the ID type is fixed to `Name`. Do not write `LdapRepository<Person, Long>` like a relational database repository, and do not annotate a `String uid` field with `@Id`.

### Do not concatenate DNs as arbitrary strings

When building a DN from input, use the DN API to handle special characters:

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

Name personDn = LdapNameBuilder.newInstance("ou=people")
        .add("uid", userUid)
        .build();
```

The snippet above creates a **relative DN** with respect to the `ContextSource` base if the application is configured as in the example. DN escaping rules (RFC 4514) **differ** from search filter value escaping (RFC 4515), so do not use filter escaping operations to construct a DN.

## 5. `@Attribute`: Mapping Entry Attribute Values

By default, **valid fields on an ODM entity are mapped to an LDAP attribute with the same field name** if no annotation changes that behavior. This is very easy to miss for developers used to JPA who assume only annotated fields are persisted.

Example:

```java
// Java field named "description" -> LDAP attribute "description" by default.
private String description;

// Field name differs from LDAP attribute name: mapping must be declared.
@Attribute(name = "cn")
private String fullName;

@Attribute(name = "mail")
private Set<String> emailAddresses;
```

If `fullName` does not have `@Attribute(name = "cn")`, ODM will try to map it under the name `fullName`, whereas the `inetOrgPerson` schema typically uses `cn`. As a result, reading may return no data, or creating/updating an entry may target the wrong attribute and be rejected by the server.

### 5.1. Configuration properties of `@Attribute`

| Property | Effect | Use Case |
| --- | --- | --- |
| `name` | LDAP attribute name to map; if omitted, the Java field name is used | `@Attribute(name = "cn")` for `fullName` |
| `readonly` | Reads the value but does not write the attribute back on persist | Read-only operational attributes such as `modifyTimestamp` |
| `type` | Declares whether LDAP/JNDI returns a string (`STRING`) or bytes (`BINARY`) | `jpegPhoto`, binary data |
| `syntax` | LDAP syntax OID string used to determine type conversion when needed | Cases where a converter requires a specific syntax |

Example of a read-only attribute:

```java
@Attribute(name = "modifyTimestamp", readonly = true)
private String lastModifiedAt;
```

`readonly = true` is used when an entity needs to **receive** a value from LDAP without sending that value back in write operations. Some operational attributes such as `modifyTimestamp` might not be returned by the LDAP server in regular queries, so you must request the appropriate attributes and verify read permissions; adding the annotation does not generate the value by itself.

Example of binary data:

```java
@Attribute(name = "jpegPhoto", type = Attribute.Type.BINARY)
private byte[] jpegPhoto;
```

The Java data type and schema syntax must be compatible. `Type.BINARY` specifies how JNDI handles the value; it does not turn a string-only attribute into binary. If complex data types or custom conversions are needed, use a `ConversionService`/converter supported by Spring LDAP and verify against a real directory.

### 5.2. Multi-valued attributes

An LDAP attribute can hold multiple values, so the Java entity can use an appropriate collection type:

```java
@Attribute(name = "mail")
private Set<String> emailAddresses;
```

For attributes that are reference DNs, Spring LDAP ODM supports collections containing `javax.naming.Name`. For instance, a group entry using the `groupOfUniqueNames` schema can map `uniqueMember` to `Set<Name>`:

```java
@Attribute(name = "uniqueMember")
private Set<Name> memberDns;
```

Verify the attribute's schema: a Java field of type `Set` does not make a single-valued (*SINGLE-VALUE*) LDAP attribute multi-valued. Also, multi-valued attributes generally do not guarantee business ordering; if order is required, a different storage model supported by the schema must be used.

## 6. `@DnAttribute`: Extracting and Constructing RDN Components

`@DnAttribute` binds a Java **`String`** field to a component of the **DN**. It differs from `@Id` in that `@Id` is the entire DN, while `@DnAttribute` is just one value within an RDN.

```java
@DnAttribute(value = "uid", index = 0)
private String uid;
```

With `@Entry(base = "ou=people")`, Lan's DN is `uid=lan,ou=people,dc=example,dc=org`. The `uid` field is read from the RDN `uid=lan`, and `index = 0` allows ODM to use this field to compute the DN during create or update operations once all required components are declared.

A key point: **`@DnAttribute` does not automatically disable normal attribute mapping**. If a class has a `String uid` field annotated with `@DnAttribute`, that field is also mapped to the LDAP attribute `uid` by default. This works well when the entry's RDN must also exist as an attribute. If you want the field to **only be used to construct the DN**, combine `@DnAttribute` with `@Transient`.

### 6.1. Using `index` according to DN position

Suppose Lan's DN is inside a department OU:

```text
uid=lan,ou=engineering,ou=people,dc=example,dc=org
```

If `@Entry(base = "ou=people")`, the remaining components are mapped as follows:

```java
@DnAttribute(value = "ou", index = 0)
@Transient
private String department;

@DnAttribute(value = "uid", index = 1)
private String uid;
```

Here, `index = 0` refers to the RDN **closest to the base** (`ou=engineering`), and `index = 1` refers to the RDN outside it (`uid=lan`). When every required `@DnAttribute` field has an `index`, ODM has the information needed to compute the DN for create/update; if a DN-forming field changes, the update operation may involve renaming or moving the entry in the DIT.

**Important precondition:** the parent entry `ou=engineering,ou=people,...` must exist; moving an entry requires permissions and LDAP server support. Do not assume modifying `department` is like editing a regular text attribute.

### 6.2. `@DnAttribute` without `index` for reading a DN component

```java
@DnAttribute("uid")
private String uid;
```

This syntax can be used to extract `uid` from the DN of a retrieved entry. When you need ODM to **automatically compute a new DN**, you must specify `index` on **every relevant `@DnAttribute` field** per the API contract. If you do not compute the DN via annotations, you can provide `@Id Name dn` explicitly.

## 7. `@Transient`: Fields Not Stored as LDAP Attributes

Spring LDAP's `@Transient` is placed on fields used solely for display, computation, or holding intermediate application data:

```java
@Transient
private String displayLabel;
```

A notable combination:

```java
@DnAttribute(value = "ou", index = 0)
@Transient
private String departmentFromDn;
```

The `departmentFromDn` field can still be read from the DN, but is **not** mapped to an LDAP attribute named `departmentFromDn`. This distinction is useful when the DIT already encodes location information in the RDN while the entry's schema does not permit storing the corresponding attribute on the child entry itself.

Do not confuse `org.springframework.ldap.odm.annotations.Transient` with `jakarta.persistence.Transient`, `org.springframework.data.annotation.Transient`, or the Java `transient` keyword: they serve different frameworks/mechanisms. In LDAP entities, use the proper Spring LDAP ODM annotation.

## 8. Complete Entity Example: Mapping `inetOrgPerson`

Assume `LdapContextSource` has base `dc=example,dc=org`; users reside directly under `ou=people`. The entity below represents Lan's entry with the necessary annotations:

```java
import java.util.Set;
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.DnAttribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;
import org.springframework.ldap.odm.annotations.Transient;

@Entry(
    base = "ou=people",
    objectClasses = {"top", "person", "organizationalPerson", "inetOrgPerson"}
)
public class Person {

    @Id
    private Name dn;

    @DnAttribute(value = "uid", index = 0)
    private String uid;

    @Attribute(name = "cn")
    private String fullName;

    @Attribute(name = "sn")
    private String surname;

    @Attribute(name = "mail")
    private Set<String> emailAddresses;

    @Attribute(name = "modifyTimestamp", readonly = true)
    private String lastModifiedAt;

    @Transient
    private String displayLabel;

    public Person() {
    }

    // Add getters/setters for the fields following project source code conventions.
}
```

**Explanation:**

| Field | Data Source or Role |
| --- | --- |
| `dn` | Full LDAP DN, annotated with `@Id` |
| `uid` | RDN `uid=...`; also the LDAP attribute `uid` via default mapping |
| `fullName` | LDAP attribute `cn`, renamed via `@Attribute` |
| `surname` | LDAP attribute `sn`, required by the `person` class |
| `emailAddresses` | Values of the `mail` attribute if present on the entry |
| `lastModifiedAt` | Value of `modifyTimestamp` if returned by the server, not written back |
| `displayLabel` | Application-only field, not persisted to LDAP |

The example assumes `ou=people,dc=example,dc=org` already exists, the application account has appropriate permissions, attributes satisfy the schema, and `uid` is a valid RDN value. When actually creating an entry, values for `cn`, `sn`, and other required attributes according to the deployed schema must be provided.

### 8.1. Connecting the entity to a repository

```java
import java.util.List;
import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository extends LdapRepository<Person> {
    List<Person> findByUid(String uid);
}
```

The `findByUid` method searches by the **LDAP attribute** mapped from the `uid` field. It does not replace querying by DN and does not guarantee `uid` uniqueness across the entire DIT; two different subtrees may share the same `uid` value if the directory and business policy allow it. Use `List<Person>` when the application has no explicit uniqueness constraint.

### 8.2. Accessing ODM with `LdapTemplate`

```java
import javax.naming.Name;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

Name relativeDn = LdapNameBuilder.newInstance("ou=people")
        .add("uid", "lan")
        .build();

Person lan = ldapTemplate.findByDn(relativeDn, Person.class);
```

In this example, `ldapTemplate` is a bean already configured to connect to the directory. The DN passed to `findByDn` is built relative to the assumed `ContextSource` base; check the base rules in your actual configuration to avoid duplicating `dc=example,dc=org`. `findByDn` uses the **DN** to locate the entry; the repository's `findByUid` uses an **attribute** to search.

Beyond reading, ODM also supports `create`, `update`, and `delete` operations via `LdapTemplate` and appropriate repository operations. Annotations define mapping metadata; the server still validates schema, parent DN, write permissions, and integrity constraints.

## 9. Choosing Annotations by Scenario

| Requirement | Annotation or Approach | Why |
| --- | --- | --- |
| Declare an entity under the `inetOrgPerson` schema | `@Entry(objectClasses = {...})` | ODM identifies the entry type and classes to write |
| Store users under a fixed OU | `@Entry(base = "ou=people", ...)` | Specifies the root branch for the entity |
| Store the entry's distinguished name | `@Id Name dn` | DN is the ID of an LDAP entity |
| `fullName` in Java corresponds to `cn` in LDAP | `@Attribute(name = "cn")` | Java field name and attribute name differ |
| Java field and LDAP attribute share the same name | `@Attribute` may be omitted | ODM maps by field name by default |
| Read server-managed modification time | `@Attribute(name = "modifyTimestamp", readonly = true)` | Do not send operational value back on persist |
| Map photo as bytes | `@Attribute(name = "jpegPhoto", type = Attribute.Type.BINARY)` | JNDI must handle the value as binary |
| Read `uid` from RDN and compute DN when creating an entry | `@DnAttribute(value = "uid", index = 0)` | Links the field value to the RDN |
| Extract OU from DN without writing it as a user attribute | `@DnAttribute(value = "ou", index = 0)` + `@Transient` | Separates identity metadata from attributes |
| Hold a display string only for the UI | `@Transient` | Excludes the field from LDAP mapping |

## 10. Common Errors

| Symptom | Possible Cause | What to Check |
| --- | --- | --- |
| Repository does not handle entity properly | Using `@Entity`/`@Id` from JPA or Spring Data Commons | Verify imports from `org.springframework.ldap.odm.annotations` |
| Cannot find entry by ID | `@Id` placed on `String uid`, or DN missing/doubling base | Use `Name` and verify DN is relative to `ContextSource` |
| `fullName` has no value | Field does not declare `@Attribute(name = "cn")` | Check actual attribute name in the directory |
| Server reports schema violation when creating entry | `@Entry.objectClasses` missing a class or entity missing MUST attributes | Inspect objectClass/schema and data before writing |
| Update tries to write operational attribute | Field `modifyTimestamp` not marked `readonly` | Use `@Attribute(readonly = true)` if reading is needed |
| UI field gets saved as an LDAP attribute | Forgot `@Transient`; ODM maps field by name automatically | Annotate non-persisted fields |
| `@DnAttribute` adds an unexpected attribute to the entry | Assumed it only extracts information from the DN | Combine with `@Transient` when the field exists only in the DN |
| Computed DN swaps OU and UID positions | Inverted `index` or missing `index` on some DN fields | Check RDN order relative to `@Entry.base` |
| Moving an entry breaks group references | RDN value changed, old DN remains in `member`/`uniqueMember` | Check Modify DN, ACLs, references, and server policy |
| Binary/multi-valued data fails to map properly | Java type or `@Attribute.type` incompatible with schema | Check LDAP syntax, JNDI types, and converters |

## 11. Testing Mappings Against a Directory

Valid Java annotation syntax does not guarantee a valid entry. Test against a development LDAP server or test directory with a schema matching the production environment:

1. **Read an existing entry:** create an `inetOrgPerson` entry with DN, `uid`, `cn`, `sn`, `mail`; use `findByDn` or a repository to verify each field.
2. **Verify DN and RDN:** check that `@Id` holds the expected DN and `@DnAttribute("uid")` receives the right `uid` from the RDN.
3. **Check renamed fields:** verify `fullName` receives data from `cn`; add an unannotated field to a test entity to observe the default mapping mechanism.
4. **Check `@Transient`:** change `displayLabel`, call update on the test entry, and verify the directory does not create an attribute with that name.
5. **Check readonly:** attempt to read `modifyTimestamp` when the directory allows it; verify update operations do not send back the server-managed attribute.
6. **Check entry creation:** instantiate an object with `uid`, `cn`, `sn`, and either an explicit DN or one computed from `@DnAttribute(index=...)`; verify the entry is created in the expected OU.
7. **Check RDN changes:** in a test branch only, try changing the DN-forming value, verifying the new DN, rename permissions, and DN references if any.
8. **Check schema and errors:** intentionally omit a required attribute in an isolated test to observe the directory error; do not rely on annotations to bypass the schema.

If the environment uses TLS certificates and service accounts, keep LDAP connections secure, grant least-privilege permissions for tests, and use dummy data. When searching with input-based filters, use `LdapQueryBuilder`/filter builders rather than string concatenation to prevent LDAP injection; ODM annotations **do not automatically protect** filter expressions manually built by the application.

## 12. Practice Questions

**Question 1.** Class `Person` has `@Entry` and a `String uid` field annotated with `org.springframework.data.annotation.Id`. Is the entity compliant with LDAP ODM?

*Hint:* No. You need `org.springframework.ldap.odm.annotations.Id` on a field of type `Name` holding the DN; a separate `uid` field is used for the RDN/attribute.

**Question 2.** Why can `@DnAttribute("ou")` on a `department` field cause an attribute write error even when the goal is only to read the OU from the DN?

*Hint:* ODM still maps the field by name to an LDAP attribute. Add `@Transient` if it only reflects a DN component and the entry schema does not include `department`.

**Question 3.** Java field `fullName` must map to LDAP `cn`. Which annotation should you choose?

*Hint:* `@Attribute(name = "cn")`.

**Question 4.** With `@Entry(base = "ou=people")`, the desired DN is `uid=lan,ou=engineering,ou=people,dc=example,dc=org`. How should `index` be set?

*Hint:* `@DnAttribute(value = "ou", index = 0)` for `engineering`; `@DnAttribute(value = "uid", index = 1)` for `lan`. Both components must be fully declared if you want ODM to compute the DN automatically.

**Question 5.** An attribute `modifyTimestamp` needs to be read for display, but the server does not allow modifying it. What should you do?

*Hint:* Use `@Attribute(name = "modifyTimestamp", readonly = true)`; verify read permissions and how to request operational attributes from the server.

## 13. Key Takeaways

- **`@Entry` + `@Id`** are foundational: one identifies the entry type and base, and the other holds the DN using `Name`.
- **`@Attribute`** maps attribute values; unannotated fields can still be mapped by default using their field name.
- **`@DnAttribute`** binds a `String` field to an RDN; when automatic DN calculation is needed, provide `index` completely and in the proper order.
- **`@Transient`** excludes a field from attribute mapping; it can be combined with `@DnAttribute` to keep DN data without writing an attribute.
- Spring Data LDAP repositories must use **Spring LDAP ODM annotations**. Schema, access permissions, search base, and real-directory testing still determine whether an LDAP operation succeeds.

**References:**

- [Spring LDAP Reference — Object-Directory Mapping](https://docs.spring.io/spring-ldap/reference/odm.html)
- [Spring LDAP API — Package `org.springframework.ldap.odm.annotations`](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/odm/annotations/package-summary.html)
- [Spring LDAP API — `DnAttribute`](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/odm/annotations/DnAttribute.html)
- [Spring LDAP API — `Attribute`](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/odm/annotations/Attribute.html)
- [Spring Data LDAP Reference — Configuration and Repositories](https://docs.spring.io/spring-data/ldap/reference/ldap/configuration.html)
- RFC 4512 (*LDAP Directory Information Models*); RFC 4514 (*String Representation of Distinguished Names*).
