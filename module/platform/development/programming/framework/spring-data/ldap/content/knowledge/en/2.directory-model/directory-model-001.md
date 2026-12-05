# Entries and attributes in an LDAP record

## Learning objectives

After this lesson, you will be able to:

- Identify an **entry** in an LDAP directory tree, and read an entry's distinguished name (**DN**) and **attributes**.
- Distinguish **attribute types**, **attribute values**, single-valued/multi-valued attributes, and operational attributes.
- Explain the role of `objectClass` and the schema in determining what data can be stored.
- Map an LDAP entry to a Java object using **Spring Data LDAP**, and know when to use a repository versus `LdapTemplate`.

This provides the foundation for searching, updating, and managing users/groups in Java applications connected to a directory service.

## 1. What is an entry?

**LDAP (Lightweight Directory Access Protocol)** organizes data into **entries** within a **Directory Information Tree (DIT)**. Each entry represents a named object in the directory, such as a user, department, group, or device.

An entry has two distinct components:

1. **DN (Distinguished Name)**: a name identifying the entry's location in the DIT.
2. **A set of attributes**: the information stored for the entry, such as name, email, phone number, and object classes.

Example directory tree:

```text
dc=example,dc=org
└── ou=people
    ├── uid=an.nguyen
    └── uid=lan.tran
```

The entry `uid=an.nguyen` is located under `ou=people`. Its full DN is:

```text
uid=an.nguyen,ou=people,dc=example,dc=org
```

Here, `uid=an.nguyen` is the **Relative Distinguished Name (RDN)**, which is the naming part that distinguishes the entry from its siblings. `ou=people` and `dc=example,dc=org` indicate the parent levels. The DN identifies the entry in the tree; the value of an individual attribute such as `uid` or `mail` is not implicitly a directory-wide unique identifier.

> **Note:** LDAP is not a relational database. An entry is not equivalent to a table row in the sense of having an integer primary key, fixed columns for every record, and JOIN relationships. The data model follows the DIT, attributes defined by the schema, and the rules of the directory service.

## 2. Reading an entry in LDIF format

**LDIF (LDAP Data Interchange Format)** is a text format commonly used to represent, exchange, or import/export LDAP data. A sample employee entry:

```ldif
dn: uid=an.nguyen,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an.nguyen
cn: An Nguyen
sn: Nguyen
givenName: An
mail: an.nguyen@example.org
mail: an.work@example.org
telephoneNumber: +842812345678
description: Sample employee account
```

Reading the example from top to bottom:

| LDIF line | Meaning |
| --- | --- |
| `dn` | The name of the **entry**, not a regular data attribute of the entry. |
| `objectClass` | A **multi-valued attribute** representing the object classes to which the entry belongs. |
| `uid` | Login ID or application identifier; in this example, it is also the attribute used to form the RDN. |
| `cn` | `commonName`, the common name; can be multi-valued if the schema allows. |
| `sn` | `surname`, family name as required by the `person` class schema. |
| `givenName` | Given name. |
| `mail` | Has two email values; both lines still belong to **one attribute type**. |
| `telephoneNumber` | Phone number; validation/matching depends on the syntax and matching rule. |
| `description` | Descriptive information. |

Do not confuse the number of lines in LDIF with the number of attributes. `mail` appears on two lines because one attribute has two values; `objectClass` appears on four lines for the same reason. The order of values in a multi-valued attribute is **not guaranteed**; applications should not rely on the "first email" unless an explicit convention exists.

**The RDN and the attribute are related, not identical.** In this example, the RDN is `uid=an.nguyen` and the entry also has `uid: an.nguyen`. Under standard LDAP naming rules, the value used in the RDN must correspond to an attribute value of the entry. However, the DN is the name in the DIT, while `uid` remains queryable data; changing the naming component may require a **rename/ModifyDN** operation rather than merely changing the attribute value.

## 3. Structure of an attribute

An attribute in LDAP consists of an **attribute description** and **one or more values**.

```text
mail: an.nguyen@example.org
│     └── value
└──────── attribute description (type: mail)
```

Key components:

| Component | Explanation | Example |
| --- | --- | --- |
| **Attribute type** | Name or OID defining the attribute. | `cn`, `uid`, `mail`, `2.5.4.3` |
| **Attribute option** | Additional option in the attribute description, if supported by the schema/server. | `cn;lang-vi` |
| **Value** | Actual data, which must conform to the type's syntax. | `An Nguyen` |
| **Syntax** | Schema-level LDAP data type, such as string, integer, DN, binary data, etc. | Directory String, DN |
| **Matching rule** | Comparison rule used when searching, checking equality, or sorting if supported. | `caseIgnoreMatch` |

### 3.1. Single-valued and multi-valued

- **Single-valued attribute**: the schema allows at most one value to be present in the entry.
- **Multi-valued attribute**: the schema allows multiple values of the same type, such as `mail` in the sample or `member` in many group models.
- **A missing attribute** is different from **an attribute with an empty string**: an absent attribute has no value; whether an empty value is valid depends on the syntax/schema and the server.

You cannot infer "single-valued" just because an entry currently has a single `cn` line. Check the schema definition, especially the `SINGLE-VALUE` flag, before deciding whether to use `String` or `Set<String>` in Java.

### 3.2. Attribute names, case sensitivity, and matching

Attribute names such as `cn` and `CN` are interpreted case-insensitively in the LDAP model. However, **value comparison** depends on the matching rule defined in the schema: not all attributes compare strings in the same way.

A type can also have alternative names or an OID; for example, `cn` is commonly defined by the OID `2.5.4.3`. Applications should use attribute names consistent with the schema and avoid arbitrarily changing case or trimming whitespace from values before knowing the corresponding rules.

### 3.3. Strings, DNs, and binary data

Not every attribute value is a text string. Some attributes like `jpegPhoto` store binary data; many attributes referencing group members store the **DN** of another entry.

In LDIF, data requiring encoding may appear with `::` to denote **Base64**:

```text
description:: QW4gTmd1eWVu
```

This is a way of representing a value in an LDIF file, **not** a sign of creating a different `description:` attribute. When mapping to Java, the type `String`, `byte[]`, `Name`, or a collection must match the attribute type, the library, and the LDAP provider configuration.

## 4. Why do `objectClass` and schema matter?

The schema defines which attributes are allowed, which are required, their syntax, matching rules, and inheritance relationships between object classes. Every standard LDAP entry has the `objectClass` attribute.

The sample entry belongs to the inheritance chain:

```text
top (ABSTRACT)
  └── person (STRUCTURAL)
       └── organizationalPerson (STRUCTURAL)
            └── inetOrgPerson (STRUCTURAL)
```

With `inetOrgPerson`, the **required** attributes inherited from `person` include `cn` and `sn`; attributes such as `uid`, `mail`, and `givenName` are permitted optional attributes under the standard schema. Therefore:

- You cannot create a valid `inetOrgPerson` entry while omitting `cn` or `sn` just because the application does not use them.
- `mail` can be omitted; `mail` is an optional attribute, not a condition for the entry to exist.
- `uid` is used as the RDN in the example, but the `inetOrgPerson` schema **does not require every user to be named by `uid`**. The DN may use another naming attribute, depending on directory rules.
- The server may automatically add `objectClass` superclasses and enforce additional schema or naming rules.

The three common kinds of object classes are **ABSTRACT** (inheritance base), **STRUCTURAL** (primary object type), and **AUXILIARY** (adds capabilities/attributes when permitted). An entry can declare multiple `objectClass` values, yet structural classes in an inheritance chain do **not** mean multiple independent object types.

When performing CRUD operations through Spring Data LDAP, "object class violation" errors often occur due to missing required attributes, using attributes not permitted by the schema, or an invalid combination of object classes. Check the schema before assuming it is a repository bug.

## 5. User attributes and operational attributes

Two common groups of information exist in LDAP:

| Group | Examples | Characteristics |
| --- | --- | --- |
| **User attribute** | `cn`, `sn`, `uid`, `mail` | Describes the object; usually returned when searching for regular attributes and when the account has read permission. |
| **Operational attribute** | `createTimestamp`, `modifyTimestamp`, `creatorsName`, `modifiersName` | Reflects directory operations/administration; usually **not returned by default**, may need to be requested explicitly by name, and requires appropriate permissions. |

Attributes such as `memberOf` also depend on server specifics, overlays, or synchronization mechanisms; you should not assume every LDAP server provides them or allows writing them directly. Seeing only a few attributes in a query result does not mean the remaining attributes do not exist: the cause may be the requested attribute scope, access control (ACL), or server operational behavior.

## 6. Mapping entries to Java with Spring Data LDAP

Spring Data LDAP provides repositories built on Spring LDAP's **Object-Directory Mapping (ODM)**. `@Entry` specifies the object classes and relative base DN; `@Id` maps the DN; `@Attribute` maps the attribute name; `@Transient` ignores application-only fields.

Example of an entity corresponding to the LDIF entry above:

```java
import java.util.Set;
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;
import org.springframework.ldap.odm.annotations.Transient;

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
    private String username;

    @Attribute(name = "cn")
    private String fullName;

    @Attribute(name = "sn")
    private String surname;

    @Attribute(name = "givenName")
    private String givenName;

    @Attribute(name = "mail")
    private Set<String> emails;

    @Transient
    private String labelForUi;

    public Name getDn() { return dn; }
    public String getUsername() { return username; }
    public String getFullName() { return fullName; }
    public Set<String> getEmails() { return emails; }

    // Add constructors/getters/setters needed for the application.
}
```

Explanation of the mapping choices:

- **`@Entry`** declares the chain of object classes managed by the entity; `base = "ou=people"` is the relevant search/creation scope, **relative to the configured `ContextSource` base DN**.
- **`@Id Name dn`** represents the DN via `javax.naming.Name`. This is not a JPA `long id` field; whether the DN is interpreted as relative or full depends on the `ContextSource` configuration and the specific operation.
- **`@Attribute(name = "uid")`** allows the Java field name to be `username` even though the LDAP attribute is named `uid`.
- **`Set<String> emails`** represents `mail` values without assuming order; choose a collection type that fits both requirements and actual mapping behavior.
- **`@Transient`** prevents Spring LDAP from attempting to write the `labelForUi` field as an LDAP attribute not defined in the schema.

`@Attribute` is not always required: if the Java field name matches the LDAP attribute name exactly, ODM can map by field name. However, declaring the name explicitly helps readers align Java fields with the schema and reduces confusion when following different naming conventions.

### 6.1. Repository for accessing mapped entries

```java
import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository extends LdapRepository<PersonEntry> {
    // Inherits repository operations with the identifier key as DN (Name).
}
```

`LdapRepository<PersonEntry>` enables the application to work with LDAP entities. The repository's identifier key is `javax.naming.Name`, rather than a numeric JPA ID type. Successful reads/writes still depend on the schema, base DN, bind account permissions, and the actual state of the directory.

### 6.2. Querying by attribute with `LdapTemplate`

For conditional queries, Spring LDAP provides `LdapTemplate` and `LdapQueryBuilder`:

```java
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

// ldapTemplate is configured by Spring from ContextSource.
public PersonEntry findPerson(LdapTemplate ldapTemplate, String username) {
    LdapQuery ldapQuery = query()
        .base("ou=people")
        .where("uid").is(username);

    return ldapTemplate.findOne(ldapQuery, PersonEntry.class);
}
```

Here, `where("uid").is(username)` searches for an **entry** based on the **attribute value** `uid`; `PersonEntry.class` specifies the Java type mapped by ODM. The method may return `null` when there is no match; multiple-result scenarios should be handled according to the specific API contract.

**Security:** Use the query builder or Spring LDAP's parameterization mechanism for external input. Avoid concatenating strings like `"(uid=" + username + ")"` into an LDAP filter, because special characters can alter the query semantics. Restrict the search base, bind account permissions, and returned attributes as needed.

## 7. Inspecting entries directly from the directory

If you have a sample LDAP server, you can try querying only the needed attributes using the `ldapsearch` tool (common OpenLDAP client syntax):

```bash
ldapsearch -LLL -x \
  -H "ldaps://ldap.example.org:636" \
  -D "uid=reader,ou=service,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" \
  "(uid=an.nguyen)" dn objectClass cn sn uid mail
```

- `-H` selects the server and LDAPS connection; requires a trusted TLS certificate.
- `-D` and `-W` specify the bind DN and prompt for the password, respectively.
- `-b` sets the base DN for the search.
- The string `"(uid=an.nguyen)"` is the **LDAP filter**, and the trailing names restrict the list of attributes to return.
- `dn` in the result is the entry name; `objectClass`, `cn`, `mail`, etc., are the attributes.

The URLs, accounts, and data above are **examples** only, not a live service. When observing real results, note that the server may hide attributes due to ACLs or require operational attributes to be requested explicitly by name.

## 8. Common data modeling mistakes

| Misconception | Consequence | How to handle |
| --- | --- | --- |
| Assuming `dn` is an attribute that can be updated like `mail` | Incorrect rename or failed update | Distinguish entry identity from attributes; use a DN rename operation when needed. |
| Assuming `uid` is always unique across the entire system | Duplicate matches or wrong user mapping | Clarify uniqueness policies and base DN scope; use the DN to identify an entry in the directory. |
| Storing only a single `mail` when LDAP contains multiple values | Data loss on read/write | Use a collection when preserving multi-valued attributes; understand replace semantics. |
| Omitting `cn` or `sn` for `inetOrgPerson` | Server rejects entry creation/modification | Respect inherited `MUST` attributes in the schema. |
| Adding arbitrary Java attributes to an entity | Schema error on write | Map attributes permitted by the schema; use `@Transient` for application-only data. |
| Relying on the order of multi-valued attributes | Unstable logic | Use explicit criteria instead of selecting elements by arbitrary position. |
| Concatenating LDAP filters directly from input | Invalid syntax or LDAP injection | Use `LdapQueryBuilder` with escaped comparisons. |
| Assuming missing `modifyTimestamp` means the entry has no modification metadata | Misdiagnosis | Check how operational attributes are requested and the ACLs of the reading account. |

## 9. Knowledge check scenario

Suppose you receive the following entry:

```ldif
dn: uid=lan.tran,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan.tran
cn: Lan Tran
sn: Tran
mail: lan@example.org
mail: lan.work@example.org
```

**Question A.** How many `mail` values does this entry have? How many `mail` attribute types are there?

**Question B.** If you remove the `sn` line and send a create-entry operation, what is likely to happen?

**Question C.** If you change the RDN from `uid=lan.tran` to `uid=lan.nguyen`, can you simply update the `username` field in Java and treat that as renaming the DN?

**Suggested answers:**

- **A:** Two values belonging to **one** `mail` attribute type.
- **B:** The standard `inetOrgPerson` schema inherits the mandatory requirement for `sn`; a schema-enforcing server will typically reject an entry missing this value.
- **C:** You cannot assume that. The RDN is part of the entry's name; renaming requires an appropriate LDAP DN-rename operation and considering updates to the related attribute.

## Key takeaways

An **entry** is the named unit of data in the DIT; the **DN** locates the entry; **attributes** hold values; and the **schema/objectClass** defines valid attributes. In Spring Data LDAP, `@Entry` describes the classes and base, `@Id` represents the DN, `@Attribute` represents data, and `LdapRepository`/`LdapTemplate` perform access. Understanding this boundary helps avoid common errors when creating, reading, and updating entries.

## References

1. [RFC 4512 — LDAP: Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512.html), especially sections 2.2, 2.5, 3.3, and 3.4.
2. [RFC 2798 — Definition of the inetOrgPerson LDAP Object Class](https://www.rfc-editor.org/rfc/rfc2798.html).
3. [Spring LDAP — Object-Directory Mapping (ODM)](https://docs.spring.io/spring-ldap/reference/odm.html).
4. [Spring Data LDAP — Usage](https://docs.spring.io/spring-data/ldap/reference/ldap/usage.html).
5. [Spring LDAP — LdapQueryBuilder API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/query/LdapQueryBuilder.html).
