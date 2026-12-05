# DN, RDN, and Component Ordering of Identifiers in LDAP

In LDAP, data is not organized into independent rows as in a relational table. Each **entry** resides at a position in the Directory Information Tree (DIT), holds a set of attributes, and is identified by a **Distinguished Name (DN)**. When using **Spring Data LDAP**, accurately understanding DNs is essential for mapping entries to Java objects, defining search scopes, and performing create, rename, or move operations in the right location.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain the difference between a DN, a Relative Distinguished Name (RDN), an LDAP attribute, and a user identifier such as `uid`.
- Read the component order of a DN accurately and determine the DN of a parent entry.
- Recognize RDNs with single or multiple attribute–value pairs; distinguish between `,` and `+`.
- Understand relative DNs with respect to a *base DN* and the impact of base configuration in Spring LDAP.
- Construct and parse DNs using Java APIs instead of manual string concatenation, while avoiding escaping errors and misplaced entries.

## 2. What Are DN and RDN?

A **DN (Distinguished Name)** is a unique name used to identify an entry along the path from the entry itself through its parent entries in the LDAP tree. In the commonly used string representation of a DN (RFC 4514), RDNs are separated by commas.

Example:

```text
uid=alice,ou=people,dc=example,dc=com
```

An **RDN (Relative Distinguished Name)** is a name that distinguishes an entry *within the scope of its immediate parent entry*. In the DN above, `uid=alice` is the RDN of the user entry; `ou=people` is the RDN of the parent entry; the `dc=example` and `dc=com` components describe the levels above.

| Component | Meaning in the Example |
| --- | --- |
| `uid=alice` | RDN of the target entry; `uid` is the attribute name, `alice` is the value. |
| `ou=people` | Organizational unit containing the user entry. |
| `dc=example` | A domain component level of the directory tree. |
| `dc=com` | Higher domain component level in the example branch. |

Commonly used labels are `cn` (*commonName*), `ou` (*organizationalUnitName*), `o` (*organizationName*), `dc` (*domainComponent*), and `uid` (*userId*). These are **attribute type** names; whether an attribute is allowed, required, or repeatable depends on the entry's schema and `objectClass`.

> A DN is not a password, a login account, or a standalone `uid` value. `uid=alice` can appear under two different parent branches; the two full DNs still identify two distinct entries.

## 3. Reading DN Order: From Entry to Ancestors

A DN is written in the order **target entry's RDN on the left, followed by the RDNs of its ancestors to the right**. It is not read in file-path directory order, where the parent typically comes before the child.

```mermaid
flowchart TB
    A["dc=com"] --> B["dc=example"]
    B --> C["ou=people"]
    C --> D["uid=alice"]
    C --> E["uid=bob"]
```

For the entry `uid=alice`:

```text
Entry DN:     uid=alice,ou=people,dc=example,dc=com
Entry RDN:    uid=alice
Parent DN:    ou=people,dc=example,dc=com
Ancestor DN:  dc=example,dc=com
```

A useful rule of thumb: **Child DN = Child RDN + comma + Parent DN** (in DN string representation). If `uid=alice` is placed under `ou=contractors,dc=example,dc=com`, the new DN is `uid=alice,ou=contractors,dc=example,dc=com`. Changing an RDN in the middle of the string changes the identifying path of that entry and all child entries beneath it.

**The order of RDNs is significant.** The following two names point to two structurally different locations, even though they contain similar pairs of characters:

```text
uid=alice,ou=people,dc=example,dc=com
ou=people,uid=alice,dc=example,dc=com
```

In the second string, `ou=people` becomes the RDN of an entry under `uid=alice`; this is a completely different tree. Never sort RDNs alphabetically.

### An RDN Can Have Multiple Values

A common RDN has a single attribute–value pair such as `uid=alice`. LDAP also supports **multi-valued RDNs** with pairs separated by `+`:

```text
cn=Alice Nguyen+uid=alice,ou=people,dc=example,dc=com
```

Here `cn=Alice Nguyen+uid=alice` is **one RDN**, and the comma after `uid=alice` separates that RDN from `ou=people`. The order of attribute–value pairs within the same multi-valued RDN carries no hierarchical meaning, unlike the order of comma-separated RDNs. The directory's schema and matching rules determine the validity and equivalence of the values.

## 4. Distinguishing DN, Attribute Name, objectClass, and Identity

Consider the illustrative LDIF data:

```ldif
dn: ou=people,dc=example,dc=com
objectClass: top
objectClass: organizationalUnit
ou: people

dn: uid=alice,ou=people,dc=example,dc=com
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: alice
cn: Alice Nguyen
sn: Nguyen
mail: alice@example.com
```

The entry with DN `uid=alice,ou=people,dc=example,dc=com` contains **attributes** such as `uid`, `cn`, `sn`, `mail`. The DN describes *where the entry resides in the tree*, while attributes describe *what information the entry contains*. `objectClass` defines schema requirements and attribute sets; for example, `inetOrgPerson` inherits the requirements of `person`/`organizationalPerson` and required attributes such as `cn` and `sn`.

An RDN typically corresponds to an attribute and value attached to the entry. When changing an RDN from `uid=alice` to `uid=alice2`, the directory may update the related attribute value depending on the *Modify DN* operation and the option to keep/delete the old RDN value. Do not assume that changing a `uid` field in a Java object is enough to automatically rename the DN on the server.

A DN is also not inherently a persistent identifier over time. An entry can be renamed or moved to another branch, causing its DN to change. If the system needs a stable reference key across entry moves, consider an immutable identifier attribute provided by the directory and the corresponding business rules, rather than storing the DN as a permanent key.

## 5. Absolute Tree DN and Base-Relative DN

When working with LDAP, it is necessary to distinguish the **full DN in the directory** from the **relative name with respect to the configured search context**.

Suppose the Spring LDAP configuration uses a base:

```yaml
spring:
  ldap:
    urls: ldap://localhost:389
    base: dc=example,dc=com
```

The names then have the following relationships:

| Role | DN / Relative Name |
| --- | --- |
| Entry in directory | `uid=alice,ou=people,dc=example,dc=com` |
| Base of LDAP context | `dc=example,dc=com` |
| Entry name relative to base | `uid=alice,ou=people` |
| Entry's own RDN | `uid=alice` |

If you change the base to `ou=people,dc=example,dc=com`, the relative name of the same entry becomes only `uid=alice`. **The entry's RDN does not change**; only the portion of the name expressed relative to the base differs. The `@Entry(base = "ou=people")` value in Spring Data LDAP is a scope relative to the configured LDAP context, and `dc=example,dc=com` should not be unconditionally appended in every operation.

When passing a DN to an API, check the documentation of the **exact method** to see whether it expects a name relative to the `ContextSource` base or a full DN. Manually appending the base twice easily produces an invalid DN, such as `uid=alice,ou=people,dc=example,dc=com,dc=example,dc=com`.

## 6. Working Safely with DNs in Java and Spring Data LDAP

### 6.1. Building DNs with `LdapNameBuilder`

Spring LDAP provides `org.springframework.ldap.support.LdapNameBuilder` to construct DNs RDN by RDN. The example below starts from the base and adds child branches:

```java
import javax.naming.ldap.LdapName;
import org.springframework.ldap.support.LdapNameBuilder;

LdapName dn = LdapNameBuilder
        .newInstance("dc=example,dc=com")
        .add("ou", "people")
        .add("uid", "alice")
        .build();

System.out.println(dn);
// uid=alice,ou=people,dc=example,dc=com
```

For user-supplied RDN values, building from individual attributes and values allows the API to handle characters that require escaping according to DN syntax. For instance, a `cn` value of `Doe, Jane` must be represented with the comma **inside the value**, rather than becoming an RDN separator:

```text
cn=Doe\, Jane,ou=people,dc=example,dc=com
```

Do not directly concatenate `"cn=" + userInput + ",ou=people,..."`: commas, plus signs, equals signs, backslashes, or spaces in special positions can break the DN structure. DN escaping and **LDAP search filter** escaping are two separate mechanisms; protecting DN values does not replace protecting query filter inputs.

### 6.2. Parsing DNs with `LdapName` and `Rdn`

`javax.naming.ldap.LdapName` supports parsing a DN into structured components:

```java
import javax.naming.InvalidNameException;
import javax.naming.ldap.LdapName;
import javax.naming.ldap.Rdn;

public class DnInspection {
    public static void main(String[] args) throws InvalidNameException {
        LdapName dn = new LdapName(
                "uid=alice,ou=people,dc=example,dc=com");

        Rdn leaf = dn.getRdn(dn.size() - 1);
        Rdn highest = dn.getRdn(0);

        System.out.println(leaf);     // uid=alice
        System.out.println(highest);  // dc=com
    }
}
```

A common point of confusion: **the DN string displays the leaf first**, whereas RDN indices in JNDI's `LdapName` go from right to left. Therefore, `getRdn(0)` corresponds to the rightmost RDN (`dc=com` in the example), while `getRdn(size() - 1)` corresponds to the target entry's RDN (`uid=alice`). Use the naming API instead of writing `split(",")` manually: escaped commas inside values are not RDN delimiters.

### 6.3. Mapping Entries with Spring Data LDAP

A repository model can be declared as follows:

```java
import javax.naming.Name;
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
    private String uid;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "sn")
    private String surname;

    // Constructors, getters, and setters compatible with the mapping mechanism.
}
```

Create a separate repository in `PersonRepository.java`:

```java
import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository extends LdapRepository<PersonEntry> {
    java.util.List<PersonEntry> findByUid(String uid);
}
```

In this example, `@Entry(base = "ou=people")` specifies the entity's branch relative to the LDAP context; `@Id` maps the entry's distinguished name; `@Attribute` maps LDAP attributes to Java fields. With `spring.ldap.base = dc=example,dc=com`, sample entries reside under `ou=people,dc=example,dc=com`. The form of the DN that the `dn` field receives during reads/writes is influenced by the application's LDAP context; you should verify how the application's `ContextSource` and repository handle the base before creating or saving new entries.

`findByUid("alice")` is a query by the `uid` **attribute value** within the repository's scope; it does not mean the argument `alice` is already a full DN. The query may return multiple entries if the data scope and schema constraints allow duplicate `uid` values. For applications requiring a single unique user, clearly define the tree scope and uniqueness rules for the attribute.

When dynamic searches with `LdapTemplate` are needed, use the filter builder API instead of manual string concatenation:

```java
import static org.springframework.ldap.query.LdapQueryBuilder.query;

java.util.List<String> matches = ldapTemplate.search(
        query().base("ou=people").where("uid").is(inputUid),
        attributes -> attributes.get("uid").get().toString()
);
```

This illustrates a query by `uid` with a relative base. Beyond this example, you must handle exceptions, missing attributes, and the actual `ContextSource` configuration. The filter builder escapes search values appropriately for the filter context; DNs built with `LdapNameBuilder` serve a different purpose.

## 7. Common Mistakes

| Mistake | Consequence | Resolution |
| --- | --- | --- |
| Reading a DN from left to right as parent → child | Selecting the wrong parent DN or misidentifying the leaf | Identify the leftmost RDN as the entry; ancestors follow to the right. |
| Swapping RDN positions | The DN points to a different branch of the tree | Preserve the exact hierarchical order of RDNs. |
| Using `split(",")` to parse a DN | Splitting erroneously on escaped commas inside values | Use `LdapName`, `Rdn`, or an LDAP utility with a built-in parser. |
| Treating `+` as a parent/child entry delimiter | Miscounting the number of RDNs | Remember `+` only joins attribute–value pairs within the same RDN. |
| Confusing `uid` or `cn` with a DN | Querying or operating on the wrong entry, especially when names collide across branches | Distinguish attribute values, RDNs, and full DNs. |
| Appending the base DN to an already fully qualified name | Creating a name with duplicated `dc=...` segments | Verify whether the API expects a full DN or one relative to the base. |
| Concatenating user input directly into DNs or filters | Syntax errors and LDAP injection risks | Use the DN builder and query/filter builder respectively. |
| Changing an RDN attribute and assuming the DN updates automatically | The directory keeps the old name, or the update is rejected | Use a directory-compatible DN rename/move operation. |

## 8. Practice Reading and Verifying DNs

**Exercise 1.** Given the DN `cn=Mai Tran,ou=engineering,ou=staff,dc=example,dc=org`, determine (a) the entry's RDN, (b) the DN of its immediate parent, and (c) the organizational branch closest to the entry.

**Answer:** (a) `cn=Mai Tran`; (b) `ou=engineering,ou=staff,dc=example,dc=org`; (c) `ou=engineering`.

**Exercise 2.** Are the following two DNs the same?

```text
uid=alice,ou=staff,dc=example,dc=com
uid=alice,ou=vendors,dc=example,dc=com
```

**Answer:** No. They share the same RDN `uid=alice` but have different immediate parents, so they identify two different locations in the tree.

**Exercise 3.** An application configures `base = dc=example,dc=com` and needs to reference the entry `cn=Doe, Jane` under `ou=people`. Provide (a) the escaped DN string and (b) the relative name with respect to the base.

**Answer:** (a) `cn=Doe\, Jane,ou=people,dc=example,dc=com`; (b) `cn=Doe\, Jane,ou=people`. This is a single `cn` value containing a comma, not two RDNs.

**Exercise 4.** Given `new LdapName("uid=alice,ou=people,dc=example,dc=com")`, what does `getRdn(0)` return and why?

**Answer:** `dc=com`, because `LdapName` indexes components starting from the rightmost RDN of the string, opposite to the DN display order.

## 9. Key Takeaways

- A **DN** is a sequence of **RDNs** locating an entry in the LDAP tree; an **RDN** distinguishes an entry only within its immediate parent.
- In DN display order, **the entry is on the left and ancestors are on the right**; RDN order cannot be swapped.
- **`,`** separates RDNs; **`+`** joins attribute–value pairs within a multi-valued RDN.
- A full DN differs from a *base*-relative DN; in Spring Data LDAP you must understand `spring.ldap.base`, `@Entry(base=...)`, and the specific API being called.
- Prefer `LdapName`/`LdapNameBuilder` for DNs and the query builder for LDAP filters; schema, `objectClass`, and search scope still determine entry and query validity.
