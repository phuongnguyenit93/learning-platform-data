# Distinguishing LDAP Attribute Names from DN Component Names

In the **Entity Mapping** chapter of **SPRING_DATA_LDAP**, a common design mistake is treating an LDAP attribute name, a Distinguished Name (DN) component, and a Java field name as three ways of writing the exact same thing. They are related, yet **they perform three distinct roles**:

- **An LDAP attribute name** identifies an attribute type on an entry, such as `uid`, `cn`, `mail`.
- **A DN component** is an Attribute Value Assertion (AVA) inside a Relative Distinguished Name (RDN), such as `uid=lan` in the DN `uid=lan,ou=people,dc=example,dc=org`.
- **A Java field name** is a property name on an application class, such as `loginName` or `emailAddress`; it can differ from the LDAP attribute name and is mapped via annotations/configuration.

A DN also describes **the entry's position in the directory tree**. In the example above, `uid=lan` is the RDN of the employee entry, while `ou=people` and `dc=example,dc=org` are components belonging to parent paths. They do not automatically become `ou` and `dc` attributes on the employee entry itself.

This matters when using Spring LDAP ODM and Spring Data LDAP. `@Entry` describes the entry type/base; `@Id` maps the DN; `@Attribute(name = "...")` maps an entry attribute; and `@DnAttribute` can map a value extracted from a DN component into a Java field. Confusing these roles can lead the application to build wrong filters, mis-map data, assemble broken DNs, or attempt to alter an RDN with a regular LDAP Modify.

**Objectives:** read DN/RDN/AVA structure; distinguish entry attributes from name components; understand the relationship between attribute types, schemas, and Java fields; use `@Id`, `@Attribute`, and `@DnAttribute` properly; build safe Search filters; and pick LDAP Modify vs. Modify DN appropriately when changing data or entry location.

## 1. Three Concepts to Separate

Consider the entry:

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

We can view this entry from three perspectives:

| Perspective | Value in Example | Meaning |
| --- | --- | --- |
| **DN** | `uid=lan,ou=people,dc=example,dc=org` | Full name locating the entry in the DIT |
| **Entry RDN** | `uid=lan` | Relative component distinguishing the entry from sibling entries |
| **Entry attributes** | `uid: lan`, `cn: Lan Nguyen`, `sn: Nguyen`, `mail: ...` | Attributes/values stored on the entry per schema |
| **Java fields** | `loginName`, `commonName`, `emailAddress` | Field names on the Java class, chosen by the developer |

A subtle point: in this example, `uid=lan` appears **both in the DN and as an attribute/value of the entry**. These two appearances are related because `uid` is the attribute used to name the entry, yet they remain two distinct views:

- In the DN, `uid=lan` is an **AVA belonging to the RDN**.
- In the entry content, `uid: lan` is an **attribute/value**.

Conversely, `ou=people` is the RDN of the **parent OU entry**; it does not mean the employee entry must contain `ou: people`. Likewise, `dc=example` and `dc=org` belong to parent entries in the tree.

### 1.1. Diagram of a DN

```mermaid
flowchart LR
    A["uid=lan"] --> B["ou=people"] --> C["dc=example"] --> D["dc=org"]
    A -. "RDN of employee entry" .-> E["Entry uid=lan"]
    E --> F["Attributes:\nuid=lan\ncn=Lan Nguyen\nsn=Nguyen\nmail=..."]
    B -. "RDN of parent OU entry" .-> G["Entry ou=people"]
```

A DN string is written in order **from the specific entry outward to the root**. Each RDN is a name component; the full DN is the sequence of RDNs joined together. Do not treat a DN as a flat string holding all attributes of the entry.

## 2. What Is an LDAP Attribute?

An LDAP entry contains a set of **attributes**. Each attribute has:

- **Attribute description:** attribute type name and optional options.
- **One or more values:** the number of values depends on the schema and data.
- **Matching rules/syntax:** defined in the schema, such as Directory String, Integer, DN, Generalized Time, or binary data.
- **Access permissions:** directory ACLs decide who can read, add, modify, or delete.

Example:

```ldif
uid: lan
cn: Lan Nguyen
sn: Nguyen
mail: lan@example.org
telephoneNumber: +842839001234
```

Here:

| Attribute Type | Value | Role |
| --- | --- | --- |
| `uid` | `lan` | Login/business identifier per the system schema |
| `cn` | `Lan Nguyen` | Common name |
| `sn` | `Nguyen` | Surname |
| `mail` | `lan@example.org` | Email |
| `telephoneNumber` | `+842839001234` | Phone number |

Attribute types are defined in the **LDAP schema**, not created by Java field names. For example, `mail` may be defined in the schema with its own syntax, equality matching rule, and cardinality. Renaming a Java field from `email` to `emailAddress` does not rename the attribute in the LDAP schema.

### 2.1. Attribute names and OIDs

A schema can publish an attribute type via a descriptor and an OID:

```text
NAME: "uid"
OID: 0.9.2342.19200300.100.1.1
```

The descriptor name `uid` is human-readable; the OID identifies the attribute type in the schema. Different names may alias the same attribute type per schema definition, and the server handles descriptors/OIDs according to its rules.

Do not invent arbitrary attribute names like `employeeLogin` and send Search/Modify requests if the server lacks that attribute type. The server may return `undefinedAttributeType (17)`. Adding a new attribute type requires directory schema management, not just adding a Java field.

### 2.2. Attribute descriptions can include options

In Search/attribute selection, an attribute description may include options:

```text
cn
cn;lang-en
userCertificate;binary
```

`cn`, `cn;lang-en`, and `userCertificate;binary` illustrate attribute descriptions/options in LDAP. Options such as language or binary transfer apply to **attribute descriptions**, not to ordinary RDN components in a DN.

Per DN syntax (RFC 4514), an AVA uses an **attribute type** (descriptor or OID) with a value; do not place attribute options like `;lang-en` into a DN as if they were RDN components. When mapping an attribute with options, verify library/server support and do not turn an option into a Java field by assumption.

## 3. DN, RDN, and AVA

### 3.1. DN is the entry's full name

A DN (*Distinguished Name*) identifies an entry in the Directory Information Tree (DIT). Example:

```text
uid=lan,ou=people,dc=example,dc=org
```

Reading left to right:

1. `uid=lan`: RDN of the employee entry.
2. `ou=people`: RDN of the parent OU entry.
3. `dc=example`: RDN of the next domain entry.
4. `dc=org`: RDN at the higher level in the example.

A DN is a tree-structured name; it is not an immutable primary key. If the entry is renamed or moved, its DN changes.

### 3.2. RDN distinguishes an entry from its siblings

An RDN (*Relative Distinguished Name*) is the entry's relative name within its parent context. In:

```text
uid=lan,ou=people,dc=example,dc=org
uid=nam,ou=people,dc=example,dc=org
```

the two entries share parent `ou=people,dc=example,dc=org`, yet have different RDNs: `uid=lan` and `uid=nam`.

An RDN does not have to contain only a single AVA. A **multi-valued RDN** can hold multiple AVAs joined with `+`:

```text
cn=Lan Nguyen+uid=lan,ou=people,dc=example,dc=org
```

In this example, the first RDN contains two assertions:

- `cn=Lan Nguyen`
- `uid=lan`

This is still **one RDN**, not two separate tree levels. Do not split DNs by `+` or commas with simple string operations.

### 3.3. AVA consists of an attribute type and an assertion value

An AVA (*Attribute Value Assertion*) is a pair:

```text
attributeType = attributeValue
```

For example, `uid=lan` has:

- Attribute type: `uid`.
- Assertion value: `lan`.

In a DN, `uid` is not a Java field name; `lan` is not a child entry. It is a name/value pair forming an RDN.

## 4. DN Components Are Not All Attributes of the Entry

This is the most critical distinction when mapping:

```text
Employee entry DN:
    uid=lan,ou=people,dc=example,dc=org

Employee entry attributes:
    objectClass
    uid
    cn
    sn
    mail
    telephoneNumber
```

The parent OU entry has its own DN and attributes:

```ldif
dn: ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people
description: Employee directory
```

The domain entry in the example could be:

```ldif
dn: dc=example,dc=org
objectClass: top
objectClass: domain
dc: example
```

Therefore:

- `ou=people` in the employee's DN says the entry sits under the `people` OU.
- It **does not automatically add** an `ou: people` attribute to the employee entry.
- `dc=example,dc=org` in the DN indicates the naming context/parent path.
- It **does not automatically add** two `dc` attributes to the employee entry.
- If the application needs the employee's department/OU name, determine the data source: read the RDN/ancestor DN, read a business attribute like `departmentNumber`, or look up the parent entry. Do not assume they are equivalent.

### 4.1. When the RDN attribute is also an entry attribute

In entry `uid=lan,...`, the `uid` attribute typically has value `lan` matching the RDN. This allows Searching with a filter:

```text
(uid=lan)
```

However, filters and DN lookups differ:

| Query Approach | Condition |
| --- | --- |
| **Lookup by DN** | Targets the exact entry name `uid=lan,ou=people,...` |
| **Search filter `(uid=lan)`** | Finds entries in the chosen base/scope whose `uid` attribute matches `lan` |
| **Search filter `(cn=Lan Nguyen)`** | Finds entries whose `cn` attribute matches the name, regardless of whether RDN uses `uid` or `cn` |

Do not conclude an entry can only be searched by the attribute appearing in its RDN. Conversely, an attribute such as `mail` can be searched even though it never appears in the DN.

### 4.2. Same attribute name on parent and child entries

Entries at different levels can share an attribute type:

```text
OU entry:
    DN: ou=people,dc=example,dc=org
    attribute: ou=people

Person entry:
    DN: uid=lan,ou=people,dc=example,dc=org
    attribute: uid=lan
```

An attribute name like `ou` can appear in a person's DN as the **parent's RDN**, without making `ou` an attribute of the person. When Searching at `ou=people` with `SUBTREE` scope, results may include child entries; each result still has its own attributes.

## 5. Java Field Names Do Not Have to Match LDAP Attribute Names

A Java class can use domain-language names:

```java
public class Employee {
    private String loginName;
    private String commonName;
    private String emailAddress;
}
```

In the LDAP schema, the corresponding attributes might be `uid`, `cn`, and `mail`. Spring LDAP ODM allows explicit mapping declarations:

```java
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=people",
    objectClasses = {"inetOrgPerson"}
)
public class PersonEntry {
    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String loginName;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "sn")
    private String surname;

    @Attribute(name = "mail")
    private String emailAddress;

    public PersonEntry() {}

    public Name getDn() { return dn; }
    public String getLoginName() { return loginName; }
    public String getCommonName() { return commonName; }
    public String getSurname() { return surname; }
    public String getEmailAddress() { return emailAddress; }
}
```

Reading the mapping:

| Java Member | Annotation | Mapped Attribute/DN |
| --- | --- | --- |
| `dn` | `@Id` | Entry DN |
| `loginName` | `@Attribute(name="uid")` | Attribute `uid` |
| `commonName` | `@Attribute(name="cn")` | Attribute `cn` |
| `surname` | `@Attribute(name="sn")` | Attribute `sn` |
| `emailAddress` | `@Attribute(name="mail")` | Attribute `mail` |

Java names can change without touching the LDAP schema, provided the mapping is updated properly. Conversely, changing `@Attribute(name="mail")` to `@Attribute(name="emailAddress")` is only valid if the directory actually has an `emailAddress` attribute type; a Java field name does not create a new attribute type.

### 5.1. `@Id` maps the DN, not an attribute named `dn`

`@Id` in Spring LDAP ODM maps the entry's **DN identifier**. A DN is not a regular attribute named `dn` stored inside the entry like `mail` or `cn`.

An entity with:

```java
@Id
private Name dn;
```

does not mean the directory needs:

```ldif
dn: uid=lan,ou=people,dc=example,dc=org
dn: uid=lan,ou=people,dc=example,dc=org
```

In LDIF, the `dn: ...` line is **the entry-naming header**, outside the entry's attributes. Do not create an extra attribute named `dn` to duplicate the full DN.

### 5.2. `@DnAttribute` maps a value from the RDN

Spring LDAP ODM also provides `@DnAttribute` to map a value contained in the DN into a Java field. It differs from `@Attribute`:

- `@Attribute(name="uid")` reads/writes the entry's `uid` attribute according to the mapping and operation.
- `@DnAttribute` extracts an AVA from an RDN in the DN, according to the configured attribute type and RDN position.
- `@Id` represents the entry's DN.

Example of mapping intent:

```text
DN:
    uid=lan,ou=people,dc=example,dc=org

@Id:
    Name dn

@DnAttribute:
    loginNameFromRdn <- value "lan" of AVA uid in the RDN

@Attribute(name="uid"):
    loginName <- value of the entry's uid attribute
```

`@DnAttribute` has parameters specifying the attribute type and RDN position per the ODM API. **Index/position rules should be checked against the exact Spring LDAP version's documentation**, especially when the DN has a context base and multiple RDNs. Do not assume indices follow the display order of the DN string; write tests against your application's actual DNs.

Do not map the same concept into multiple fields and expect them to keep each other in sync automatically. If you need both the `uid` attribute and the `uid` RDN value, clearly establish which field is the authoritative write source and which is read/display-only.

## 6. `@Entry.base` and `ContextSource.base` Are Not Field Components

Spring LDAP can configure a shared base DN:

```yaml
spring:
  ldap:
    urls: ldaps://directory.example.org:636
    base: dc=example,dc=org
    username: uid=app-reader,ou=services,dc=example,dc=org
    password: ${LDAP_BIND_PASSWORD}
```

With entity:

```java
@Entry(
    base = "ou=people",
    objectClasses = {"inetOrgPerson"}
)
public class PersonEntry {
    @Id
    private Name dn;
}
```

We can interpret the base scope according to configuration:

```text
ContextSource.base = dc=example,dc=org
@Entry.base        = ou=people
Effective entry base = ou=people,dc=example,dc=org
```

`ContextSource.base` and `@Entry.base` describe **relative DN scope** in mapping/searching, not attributes of each person entry. Follow the exact relative/full DN convention of the API being called: some APIs expect DNs relative to `ContextSource.base`, while others operate on full DNs. Do not append suffixes manually with strings when the library already applies the context base, avoiding duplicating `dc=example,dc=org`.

### 6.1. Relative DN and full DN

The following two representations can refer to the same entry in two different API contexts:

```text
Full DN:
    uid=lan,ou=people,dc=example,dc=org

DN relative to ContextSource base dc=example,dc=org:
    uid=lan,ou=people
```

Do not strip suffixes manually with `substring` or `replace`. Use `Name`/`LdapName` and the base rules of the specific `ContextSource`/operation. Tests must verify the effective DN sent to the server.

## 7. Distinguishing Attribute Names in Filters from AVAs in DNs

LDAP filters and DNs have separate syntaxes:

```text
DN:
    uid=lan,ou=people,dc=example,dc=org

Search filter:
    (&(objectClass=inetOrgPerson)(uid=lan))
```

In the DN, `uid=lan` is an AVA within an RDN. In the filter, `(uid=lan)` is an assertion checking each entry's `uid` attribute. They may use the same attribute type/value, yet cannot substitute for one another.

| Need | Data/API |
| --- | --- |
| Fetch exact entry by name | DN + Lookup/Base OBJECT search |
| Find entry by UID | Filter `(uid=...)` with base/scope |
| Find entry by email | Filter `(mail=...)` |
| Determine which OU an entry belongs to | DN/parent context or a dedicated business attribute |
| Change email | LDAP Modify `mail` |
| Change UID when UID is in the RDN | LDAP Modify DN, handling naming attribute |
| Move entry to another OU | LDAP Modify DN with new superior |

### 7.1. A Search filter is not DN parsing

Search example:

```java
LdapQuery query = LdapQueryBuilder.query()
    .base("ou=people")
    .searchScope(SearchScope.SUBTREE)
    .where("objectClass").is("inetOrgPerson")
    .and("uid").is(uid);
```

Here the filter searches the `uid` attribute on entries within the Search scope. The `uid` value passes through the builder to be treated as an assertion value; do not concatenate raw input into the filter.

If you want to retrieve a known entry by DN, use Lookup/OBJECT-scope APIs with a verified DN. Do not build a filter by stuffing an entire DN into `(uid=...)`.

### 7.2. Filter escaping differs from DN escaping

| Context | Standard | Examples of Characters Requiring Attention |
| --- | --- | --- |
| LDAP Search filter assertion value | RFC 4515 | `*`, `(`, `)`, `\`, NUL |
| DN/RDN string representation | RFC 4514 | `,`, `+`, `"`, `\`, `<`, `>`, `;`, `=`, and leading/trailing spaces |

DN example:

```text
cn=Smith\, John,ou=people,dc=example,dc=org
```

The comma in `Smith\, John` is data inside the RDN value, not an RDN separator comma. Using `split(",")` will split the DN incorrectly.

Filter literal example:

```text
(cn=Smith\2c John)
```

The comma in the filter value is escaped per RFC 4515. Do not use the same escape function for both strings.

## 8. Parse DNs with `Name`/`LdapName`, Not String Split

A DN can contain:

- Escaped commas inside values.
- Plus signs in multi-valued RDNs.
- Backslashes and hex escape sequences.
- Special leading/trailing whitespace.
- Attribute types written as descriptors or OIDs.
- Multiple RDNs sharing the same attribute type at different levels.

Examples:

```text
cn=Smith\, John,ou=people,dc=example,dc=org
cn=Lan Nguyen+uid=lan,ou=people,dc=example,dc=org
uid=lan,ou=engineering,ou=people,dc=example,dc=org
```

Never do:

```java
String[] parts = dn.split(",");
String uid = parts[0].split("=")[1];
```

This code breaks when a value contains an escaped comma, when an RDN has multiple AVAs, when a value contains an equals sign, or when the DN uses an OID.

### 8.1. Using `javax.naming.ldap.LdapName`

```java
import javax.naming.InvalidNameException;
import javax.naming.ldap.LdapName;
import javax.naming.ldap.Rdn;
import java.util.List;

public final class DnReader {
    public List<Rdn> parse(String dn) throws InvalidNameException {
        LdapName name = new LdapName(dn);
        return name.getRdns();
    }
}
```

`LdapName` parses DN syntax into RDNs; `Rdn` provides APIs to inspect an RDN's type/value. JNDI's RDN list indexing follows its own convention; read the API docs and write tests instead of assuming index 0 is the leftmost element in the string.

### 8.2. Reading RDNs with multiple AVAs

An RDN can contain multiple components. Do not assume an RDN always has a single type/value. When analyzing multi-valued RDNs, use appropriate `Rdn`/`Attributes` APIs to inspect all AVAs, or a DN library with explicit support.

Example:

```text
cn=Lan Nguyen+uid=lan,ou=people,dc=example,dc=org
```

The first RDN has both `cn` and `uid`. If code only grabs "everything before the first equals sign", it drops the other AVA.

### 8.3. Do not compare DNs with raw `String.equals`

Two DN strings may differ in formatting/escaping while representing the same name under DN rules. Furthermore, matching involves attribute types, schemas, and value matching rules. Therefore:

- Never use raw string equality as the sole check to determine whether two DNs are equal.
- Parse DNs into `Name`/`LdapName` and use appropriate APIs for syntactic comparison.
- When confirming entry identity, consider a stable directory-issued ID if supported by the server.
- For matching requirements involving schemas/replication/vendors, verify against the target directory; a Java parser does not replace full server-side matching semantics.

## 9. RDN Attributes and Updating Entries

An important rule: **if you change a value used inside the RDN, you are renaming the entry**. You cannot always just send an LDAP Modify to change the attribute.

Example:

```text
Old DN:
    uid=lan,ou=people,dc=example,dc=org

New DN:
    uid=lan.nguyen,ou=people,dc=example,dc=org
```

If `uid` is the attribute used as the RDN, changing `uid: lan` to `uid: lan.nguyen` via a regular Modify may be rejected by the server with **`notAllowedOnRDN (67)`**. You must use an **LDAP Modify DN operation** to change the RDN, then verify the naming attribute and related references.

### 9.1. LDAP Modify DN

Modify DN can:

- Change an entry's RDN.
- Move an entry to another parent using new superior when permitted by the server.
- Control removal of the old RDN value via the `deleteOldRDN` protocol flag.

When `deleteOldRDN=true`, the server processes the old naming attribute value per Modify DN semantics; when false, the old value may be retained as an attribute value if valid under the schema. Exact behavior also depends on schema and server implementation.

Example moving an employee to the contractors OU:

```text
Old DN:
    uid=lan,ou=people,dc=example,dc=org

New DN:
    uid=lan,ou=contractors,dc=example,dc=org
```

This is an **entry move**. The target OU must exist, the server must allow the operation, ACLs on the old DN/new parent must allow it, and the application must update references per the directory model.

### 9.2. Spring LDAP rename

Spring LDAP provides a rename API via `LdapTemplate`:

```java
import javax.naming.Name;
import org.springframework.ldap.core.LdapTemplate;

public final class PersonDnChanger {
    private final LdapTemplate ldapTemplate;

    public PersonDnChanger(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void rename(Name oldDn, Name newDn) {
        ldapTemplate.rename(oldDn, newDn);
    }
}
```

This example is a simple adapter; pass DNs in the right format according to `ContextSource`/base and the API version in use. Do not use this method to change an email or non-RDN field.

### 9.3. Group references may be affected

If a group uses DN-based membership:

```ldif
dn: cn=engineering,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: engineering
member: uid=lan,ou=people,dc=example,dc=org
```

After changing Lan's DN, the `member` value in the group may need to be maintained by a directory/plugin or reconciled by an application workflow. Never assume every LDAP server automatically updates all references. For POSIX `memberUid`, values are usernames, so changing `uid` may require updating groups through a separate flow.

## 10. Spring Data LDAP: `@Id`, `@Attribute`, and `@DnAttribute` in the Same Model

An illustrative entity:

```java
import javax.naming.Name;
import org.springframework.data.ldap.repository.LdapRepository;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=people",
    objectClasses = {"top", "person", "organizationalPerson", "inetOrgPerson"}
)
public class PersonEntry {
    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String loginName;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "sn")
    private String surname;

    @Attribute(name = "mail")
    private String emailAddress;

    // If a separate RDN component needs mapping, @DnAttribute can be used
    // with the attribute type and position configured per ODM/version.

    public PersonEntry() {}
}

interface PersonRepository extends LdapRepository<PersonEntry> {
    java.util.List<PersonEntry> findByLoginName(String loginName);
}
```

In this example, `loginName` maps to LDAP attribute `uid` because `@Attribute(name="uid")` explicitly declares it. The derived query `findByLoginName` uses the Java property name per repository/ODM rules, which does not mean the LDAP schema must have an attribute named `loginName`. Verify property resolution for your Spring Data LDAP version.

### 10.1. Should `@DnAttribute` map the same value as `@Attribute`?

If a DN has `uid=lan` and the entry has `uid: lan`, both the DN and the attribute can hold the same information. Yet the two sources serve different purposes:

| Field | Source | Meaning |
| --- | --- | --- |
| `dn` with `@Id` | Entire DN | Entry identifier |
| `loginName` with `@Attribute(name="uid")` | Entry's `uid` attribute | LDAP data queryable/modifiable per schema and ACLs |
| Field mapped with `@DnAttribute` | AVA `uid=lan` in the RDN | Value derived from the entry name |

If the application only needs to read the login name, one mapping may suffice. If both the attribute and the RDN value are needed, clearly define which source is authoritative, verify consistency between them, and avoid two fields overwriting each other.

**Do not infer** that updating a field with `@DnAttribute` will automatically perform a Modify DN in every `repository.save` flow. To change a DN, use Modify DN APIs intentionally and integration-test ODM behavior.

## 11. `objectClass` Is Not a DN Component

Another misconception is treating `objectClass` as a naming component:

```ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Lan Nguyen
sn: Nguyen
```

Here:

- `objectClass` is a multi-valued attribute describing the entry's type per schema.
- `uid`, `cn`, `sn` are attributes holding data.
- DN/RDN defines the entry's name/position.
- `@Entry(objectClasses=...)` declares the entry type for ODM; it does not change the DN.

An entry can have `objectClass=inetOrgPerson` while using `cn` instead of `uid` for its RDN:

```text
cn=Lan Nguyen,ou=people,dc=example,dc=org
```

Therefore, do not assume the RDN is always `uid` just because the entity has a `uid` field. Also do not assume `objectClass` appears in the DN.

## 12. Attribute Name, DN Component, and Java Property in Queries

Consider an employee lookup use case:

```text
HTTP field:       loginName
Java property:    loginName
LDAP attribute:   uid
DN AVA:           uid=lan
Entry DN:         uid=lan,ou=people,dc=example,dc=org
Search base:      ou=people
Search filter:    (&(objectClass=inetOrgPerson)(uid=lan))
```

These names/values are related, yet cannot be swapped arbitrarily:

1. The HTTP contract uses `loginName` because that is the API's business name.
2. The Java entity uses `loginName` for code readability.
3. `@Attribute(name="uid")` connects the Java property to the LDAP attribute.
4. The DN contains AVA `uid=lan` because the server uses `uid` to name entries.
5. Search base `ou=people` bounds the tree scope.
6. Filter `(uid=lan)` checks the attribute on the entry; it does not parse the DN.

If the Java field is renamed to `accountName`, the mapping can still target `uid`. If the directory switches its naming convention to `cn=Lan Nguyen`, the `uid` attribute can still exist and filter `(uid=lan)` can still find the entry.

### 12.1. Derived queries and property names

Example:

```java
interface PersonRepository extends LdapRepository<PersonEntry> {
    java.util.List<PersonEntry> findByLoginName(String loginName);
    java.util.List<PersonEntry> findByEmailAddress(String emailAddress);
}
```

Repository methods use **Java property names** per the mapping, while ODM resolves the linked LDAP attributes. Do not write:

```java
findByUid(...)
```

just because the LDAP attribute is named `uid` when the entity property is actually named `loginName`, unless your project version's mapping/repository methods explicitly support it. Verify derived queries with integration tests.

## 13. Base DN, Search Scope, and DN Components Are Not the Same Thing

An LDAP Search has three main parts:

- **Base DN:** starting point for the search.
- **Scope:** match only the base entry (`OBJECT`), immediate children (`ONELEVEL`), or the entire subtree (`SUBTREE`).
- **Filter:** condition an entry must satisfy.

Example:

```text
Base:   ou=people,dc=example,dc=org
Scope:  SUBTREE
Filter: (&(objectClass=inetOrgPerson)(uid=lan))
```

`ou=people` in the base is the DN of the OU entry, not an attribute filter `ou=people` applied to every employee. A filter `(ou=people)` checks each candidate entry's `ou` attribute, and may not return person entries as expected.

### 13.1. Searching a parent OU vs. searching persons by an OU attribute

Example:

```text
Search base = ou=people,dc=example,dc=org
Filter = (objectClass=inetOrgPerson)
```

means searching for `inetOrgPerson` entries under the `people` OU within scope. Whereas:

```text
Search base = dc=example,dc=org
Filter = (ou=people)
```

means searching for entries with attribute `ou` equal to `people` under the domain base. That may return the `ou=people` OU entry itself rather than all people inside that OU.

### 13.2. Avoid duplicating the `ContextSource` base

If:

```text
ContextSource.base = dc=example,dc=org
Relative search base = ou=people
```

then the effective base is usually `ou=people,dc=example,dc=org` per Spring LDAP configuration. Passing a full DN to an API expecting a relative DN can produce a wrong DN or duplicate the suffix. Conversely, JNDI APIs not using a Spring-wrapped `ContextSource` base may require a full DN. Read the contract of the method being called and test with real requests.

## 14. Special DN Cases and Parsing Errors

### 14.1. Values containing commas

```text
cn=Smith\, John,ou=people,dc=example,dc=org
```

`Smith\, John` is a single CN value containing a comma; the escaped comma does not split the RDN.

### 14.2. Multi-valued RDN

```text
cn=Lan Nguyen+uid=lan,ou=people,dc=example,dc=org
```

The `+` joins multiple AVAs within the same RDN. Do not treat `cn` and `uid` as two tree levels.

### 14.3. OID attribute types

```text
0.9.2342.19200300.100.1.1=lan,ou=people,dc=example,dc=org
```

A DN can use an OID instead of a descriptor per schema. Code should not assume only a single hardcoded attribute name string if the directory may represent it by OID.

### 14.4. RDNs with the same attribute type at multiple levels

```text
ou=people,ou=departments,dc=example,dc=org
```

The DN has two `ou` AVAs in two different RDNs. You cannot just grab "the first `ou` value" without specifying which RDN level you want to read.

### 14.5. Whitespace and escaping

DNs have rules for leading/trailing whitespace and special characters. Do not trim an entire DN before parsing, do not decode `\xx` manually with regex, and do not unescape sequences before the parser sees the string. Use an RFC 4514-compliant DN parser.

## 15. Testing Entity Mappings

Unit tests can verify annotation mappings and DTO logic, but **integration tests against an LDAP server** are what prove schemas, DNs, RDNs, and attributes are interpreted consistently with the server.

### 15.1. Test dataset

Seed a minimal tree:

```ldif
dn: dc=example,dc=org
objectClass: top
objectClass: domain
dc: example

dn: ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people

dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Lan Nguyen
sn: Nguyen
mail: lan@example.org

dn: cn=Smith\, John,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
cn: Smith, John
sn: Smith
uid: smithj
mail: smithj@example.org
```

This LDIF illustrates a person with a `uid` RDN and a person with a `cn` RDN; both still carry `uid`/`cn` attributes in the seed data. Ensure the server schema permits the corresponding objectClasses, attributes, and naming attributes.

### 15.2. Test matrix

| Test Case | Operation | Expectation |
| --- | --- | --- |
| Attribute mapping | Read `uid`, `cn`, `mail` into differently named Java fields | Mapped accurately per `@Attribute(name=...)` |
| DN mapping | Read `@Id Name dn` | Receives right DN per base/context |
| RDN mapping | Read `uid` value from DN via `@DnAttribute` if used | Value of the designated RDN |
| Parent OU | Read person residing under `ou=people` | Does not map `ou=people` as an attribute on the person |
| Parent domain | Read DN with `dc=example,dc=org` | Does not create fake `dc` fields on the person |
| RDN using `cn` | Entry with DN `cn=Smith\, John,...` | Does not assume every person has a `uid` RDN |
| Multi-valued RDN | Entry `cn=Lan+uid=lan` | Parser/mapping handles both AVAs |
| Escaped comma | CN containing `Smith\, John` | Parsed as a single RDN value |
| OID descriptor | DN using OID attribute type | Parser/schema handles per server |
| Duplicate OU name | Multiple OUs with similar names in different branches | Base DN distinguishes entries accurately |
| Search vs. lookup | Filter `(uid=lan)` and DN lookup | Understand both results per their contracts |
| Base context | ContextSource base + @Entry base | Does not duplicate suffix |
| Derived query | `findByLoginName("lan")` | Uses proper property mapping |
| Modify non-RDN attr | Change `mail` | DN remains unchanged |
| Modify RDN attr | Change `uid` currently used in RDN | Not regular Modify; use Modify DN |
| Rename | Change `uid=lan` to `uid=lan.nguyen` | Right new DN, consistent naming attribute |
| Move | Move person to another OU | New parent DN exists, permissions suffice |
| DN references | Rename user referenced by group `member` DN | Reconcile references per server behavior |
| Filter escaping | UID containing special characters | Filter builder escapes per RFC 4515 |
| DN escaping | CN with commas/backslashes | Name API parses/builds per RFC 4514 |
| Case/alias | Descriptor/OID/case per schema | Never compare raw strings blindly |

### 15.3. Java test with `LdapName`

Example testing a DN with an escaped comma:

```java
import javax.naming.ldap.LdapName;
import javax.naming.ldap.Rdn;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class DistinguishedNameTest {
    @Test
    void parsesEscapedCommaAsPartOfRdnValue() throws Exception {
        LdapName name = new LdapName(
            "cn=Smith\\, John,ou=people,dc=example,dc=org");

        assertEquals(4, name.size());
        assertNotNull(name.getRdns());
    }

    @Test
    void parsesMultiValuedRdn() throws Exception {
        LdapName name = new LdapName(
            "cn=Lan Nguyen+uid=lan,ou=people,dc=example,dc=org");

        assertEquals(3, name.size());
        Rdn someRdn = name.getRdn(name.size() - 1);
        assertNotNull(someRdn);
    }
}
```

In Java source, `"cn=Smith\\\\, John..."` produces a string with two backslashes before the comma at runtime. When writing a Java string literal for a DN with a single backslash escape, the source needs `"cn=Smith\\, John..."`. Double-check the exact literal in your test project and preserve **one backslash in the runtime DN string**. The example above focuses on the parsing API; the chosen RDN index must not be used to assert that element is the leftmost RDN.

### 15.4. Repository mapping integration test

An integration test can verify:

```java
import java.util.List;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class PersonMappingIntegrationTest {
    private PersonRepository repository;

    @Test
    void mapsJavaPropertiesToLdapAttributeNames() {
        List<PersonEntry> result = repository.findByLoginName("lan");

        assertEquals(1, result.size());
        assertEquals("lan", result.get(0).getLoginName());
        assertEquals("Lan Nguyen", result.get(0).getCommonName());
        assertEquals("lan@example.org", result.get(0).getEmailAddress());
        assertNotNull(result.get(0).getDn());
    }
}
```

This is a skeleton; Spring test context configuration, repository bean, seeded directory, and cleanup are required. Beyond the happy-path result, include a control entry using a `cn` RDN to verify the repository does not assume RDNs always use `uid`.

## 16. Common Errors When Confusing Attribute Names with DN Components

| Symptom | Possible Cause | How to Handle |
| --- | --- | --- |
| Java field `loginName` cannot be read | Mapping does not specify `@Attribute(name="uid")` or derived property is wrong | Check ODM annotations/property mapping |
| Code querying `ou` attribute on person returns nothing | `ou=people` is only the parent OU's RDN | Read the DN/parent OU entry or the right business attribute |
| Query filter passes a DN as the `uid` value | Confused DN with attribute | Use the proper attribute/value filter or DN lookup |
| DN splits incorrectly at a comma inside CN | Used `split(",")` | Parse with `LdapName` |
| Multi-valued RDN loses a component | Assumed one RDN holds one AVA | Use APIs supporting multi-valued RDNs |
| Relative DN duplicates base | Manually appended `ContextSource` base | Follow the API's relative/full DN contract |
| Renaming UID fails with code 67 | Regular Modify on an attribute acting as RDN | Use Modify DN |
| Repository save produces unexpected DN | Confused attribute field with RDN/Id | Check `@Id`/`@DnAttribute` and ODM semantics |
| Displayed OU name is wrong | Grabbed wrong RDN by index | Identify the exact level and test the parser |
| Filter injection when UID contains parentheses | Raw string concatenation | Use builders/parameterized search |
| DN injection when UID contains commas | String concatenation for DN | Use `LdapNameBuilder`/`LdapName` |
| Comparing two DNs with `String.equals` gives wrong result | Formatting/escaping/case differences | Parse `Name` and understand matching semantics |
| Renaming Java field causes LDAP schema error | Thought Java field creates an attribute | Keep LDAP name mapped accurately to schema |
| Read RDN value does not match entry attribute | Naming attribute/entry data out of sync or server/schema specifics | Read the entry and inspect the actual server |

## 17. Mapping Design Checklist

1. **Identify full DN:** know which RDN and parent path the entry lives at.
2. **Separate RDNs from attributes:** do not map parent OUs/DCs onto leaf entity fields if they do not exist on the entry.
3. **Identify attribute types per schema:** use the exact descriptor/OID, matching rules, and syntax.
4. **Name Java fields after the domain:** use `@Attribute(name="...")` to map differing LDAP names.
5. **Use `@Id` for DN:** do not create a fake attribute named `dn`.
6. **Use `@DnAttribute` only when an AVA is truly needed:** specify attribute type and RDN position per the exact ODM version.
7. **Do not assume RDNs use `uid`:** entries may use `cn` or multi-valued RDNs.
8. **Use `Name`/`LdapName`:** never split, replace, or concatenate DNs as arbitrary strings.
9. **Separate filters from DNs:** RFC 4515 for filters, RFC 4514 for DNs.
10. **Pick the right operation:** Modify for attributes; Modify DN for RDNs/moves.
11. **Control base context:** avoid appending suffixes twice.
12. **Test escaped/multi-valued DNs:** edge-case data and multi-level OUs.
13. **Check group references:** rename/move can affect `member` DNs.
14. **Verify repositories:** derived methods use Java properties and version-accurate LDAP mappings.

## 18. Self-Check Questions

1. **What is `uid` in DN `uid=lan,ou=people,...`?** An attribute type inside an RDN's AVA, with assertion value `lan`.
2. **Does `ou=people` in a person's DN mean the person has an `ou: people` attribute?** No. It is normally the parent OU entry's RDN.
3. **How does a DN differ from an attribute?** A DN names/locates the entry; an attribute holds entry data per schema.
4. **How does an RDN differ from a DN?** An RDN is a single relative component; a DN is the chain of RDNs from the entry to the root.
5. **What makes up an AVA?** An attribute type and an assertion value.
6. **Can one RDN have multiple AVAs?** Yes, a multi-valued RDN uses `+`.
7. **Must a Java field name match the LDAP attribute name?** No; `@Attribute(name="uid")` can map field `loginName`.
8. **What does `@Id` represent?** The entry's DN, not a regular `dn` attribute.
9. **How does `@DnAttribute` differ from `@Attribute`?** One extracts a value from a DN/RDN component; the other maps an attribute of the entry.
10. **Is filter `(uid=lan)` equivalent to a DN lookup?** No. A filter searches attributes within a base/scope; a DN lookup identifies an entry by name.
11. **Can filter escaping be used to build safe DNs?** No. Filters use RFC 4515; DNs use RFC 4514.
12. **Why should `split(",")` not be used to parse DNs?** Commas can be escaped in values and DNs can have multi-valued RDNs.
13. **What should be used to change the `mail` attribute?** LDAP Modify on `mail`.
14. **What should be used to change `uid` if `uid` is the RDN?** LDAP Modify DN, followed by checking the naming attribute and references.
15. **Does `@Entry(base="ou=people")` create an `ou` attribute on the person?** No; it describes the mapping's base DN.
16. **Can `ContextSource` base and entry DNs be relative?** Yes, depending on the API/context; follow the operation's convention and avoid duplicating suffixes.
17. **Should raw `String.equals` be used to compare DNs?** Not as the sole check; parse `Name` and understand matching semantics.
18. **If a Java field changes from `email` to `emailAddress`, must the LDAP schema change?** No, as long as the mapping still points to the same `mail` attribute.

**Key takeaway:** **LDAP attribute names** identify data stored on an entry; **AVAs/RDNs** form the entry's name in the DN; **Java fields** belong to the application model and connect to LDAP via mappings. In `uid=lan,ou=people,dc=example,dc=org`, `uid=lan` is the person's RDN, while `ou=people` and `dc=example,dc=org` are the parent path and do not automatically become attributes of the person. With Spring Data LDAP, use `@Id` for DNs, `@Attribute` for attributes, and `@DnAttribute` for RDN values when needed; parse DNs with `LdapName`, keep filter and DN escaping separate, and use Modify DN when changing an RDN or moving an entry. Test both mappings and operations against a real directory to avoid name confusion, data loss, and mislocated updates.
