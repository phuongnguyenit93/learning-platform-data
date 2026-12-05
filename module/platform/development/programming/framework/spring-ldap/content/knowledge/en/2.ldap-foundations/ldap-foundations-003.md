# Attribute, Attribute Value, and Multi-Valued Attribute in LDAP

In LDAP, an **entry** represents an object in the directory tree, such as a user, group, or organizational unit. An entry is identified by its **Distinguished Name (DN)** and contains **attributes**. Each attribute has an attribute name/type and one or more **attribute values**. Understanding this structure accurately is the foundation for reading, searching, and updating data with Spring LDAP.

After this lesson, you will be able to:

- Distinguish between entry, DN, attribute type, attribute value, and multi-valued attribute.
- Read attributes represented in LDIF, including when an attribute name appears multiple times.
- Explain why schema, syntax, matching rules, and the `SINGLE-VALUE` constraint affect what data can be stored.
- Search for entries by a value inside a multi-valued attribute; read and update those values via `LdapTemplate`.
- Avoid common mistakes involving value ordering, accidental data deletion, string comparison, and binary data.

## 1. How Do Entry, Attribute, and Value Relate?

Imagine an entry as an employee record in a directory:

```text
Entry: uid=lan,ou=people,dc=example,dc=org
  uid         -> {"lan"}
  cn          -> {"Lan Nguyen", "Nguyen Thi Lan"}
  sn          -> {"Nguyen"}
  mail        -> {"lan@example.org", "lan.work@example.org"}
  objectClass -> {"top", "person", "organizationalPerson", "inetOrgPerson"}
```

| Concept | Meaning | Example |
| --- | --- | --- |
| **Entry** | A record in the LDAP directory tree | User `lan`'s profile |
| **DN (Distinguished Name)** | The distinguished path used to locate the entry | `uid=lan,ou=people,dc=example,dc=org` |
| **Attribute type** | Attribute kind defined in the schema; typically uses a short name like `cn`, `mail` | `mail` |
| **Attribute value** | A value of an attribute, with a data type governed by the attribute's syntax | `lan@example.org` |
| **Multi-valued attribute** | An attribute holding multiple distinct values within the same entry | `mail` has two addresses |
| **Single-valued attribute** | An attribute type constrained by the schema to at most one value | `employeeNumber` in commonly used standard schemas |

In the example, `cn` is **one attribute with two values**, not two independent attributes sharing the same name. `objectClass` is also a multi-valued attribute: its values indicate which object classes the entry conforms to.

**Distinguishing DN from attribute data:** `dn: uid=lan,ou=people,...` specifies the entry's location/name; `uid: lan` is an attribute on the entry. The `uid=lan` part in the DN is a Relative Distinguished Name (RDN). The value used in the RDN must correspond to the entry's naming attribute, so you cannot arbitrarily delete that value as if it were an ordinary value.

## 2. Representing Attributes in LDIF

LDAP Data Interchange Format (**LDIF**) is a text format for representing LDAP entries and changes. An entry can be written as follows:

```ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Lan Nguyen
cn: Nguyen Thi Lan
sn: Nguyen
mail: lan@example.org
mail: lan.work@example.org
telephoneNumber: +84 28 1234 5678
```

Read the example according to these rules:

1. `dn` starts the entry and defines its DN; subsequent lines represent attributes/values.
2. Repeating the `mail: ...` line twice means the `mail` attribute has **two values**. This is how multiple values are represented in LDIF, rather than joining them into a comma-separated string.
3. `cn` has two display name values; `sn` in the sample entry only has one value. Simply **currently having one value** does not prove that the attribute type is marked `SINGLE-VALUE` in the schema.
4. The `objectClass` lines represent the values of the single `objectClass` attribute.

LDIF also supports the `attribute:: BASE64` form when a value needs to be Base64-encoded, such as binary data or text not suitable for plain LDIF. **Base64 is a representation encoding, not a security encryption mechanism.** When reading LDIF, do not assume every value is a simple ASCII string.

## 3. Schema Determines What Values an Attribute Can Hold

LDAP does not treat all attributes as arbitrary `key → string` pairs. The **schema** defines attribute types and entry types, including:

- **Attribute type:** name or OID, such as `cn` or `mail`.
- **Syntax:** accepted data format, such as text strings, numbers in a specialized syntax, DNs, or binary data.
- **Matching rule:** how the server compares values during filtering and equality checks, such as case-insensitive comparison for certain text attributes.
- **`SINGLE-VALUE`:** if present, an entry is allowed at most one value for that attribute type; if absent, it can hold multiple values as long as other constraints allow.
- **Object class:** specifies the groups of **required** (`MUST`) and **allowed** (`MAY`) attributes on entries of that class.

Two questions about the schema must be clearly separated:

| Question | Relevant Constraint |
| --- | --- |
| **Is an entry of this type allowed to declare** `mail`? | `MUST` / `MAY` of the object class |
| If `mail` is present, **how many values may be stored**? | `SINGLE-VALUE` constraint of the attribute type and server policy |

For instance, an `inetOrgPerson` entry typically allows storing `mail`, while the `cn` and `sn` attributes are required via the parent class `person`. The fact that `cn` is a required attribute does not mean it can hold only one name.

**The schema and server configuration are the final authority.** Do not infer whether an attribute is strictly single-valued or multi-valued solely from its name, an admin UI, or a sample entry. Different deployments may have extended schemas or custom business rules.

## 4. A Multi-Valued Attribute Is a Set of Values

In LDAP, multiple values of an attribute are normally interpreted with **set semantics**:

```text
mail = {
  "lan@example.org",
  "lan.work@example.org"
}
```

Three practical consequences are very important:

**There is no guaranteed order.** The order of lines in LDIF or the order of elements returned by an API is not a priority order guaranteed by LDAP. Do not call `getStringAttribute("mail")` and assume it is the "primary email" if `mail` has multiple values. If you need a primary email, design a business rule or a dedicated attribute permitted by the schema.

**Duplicate values under the matching rule are rejected.** When adding a value that already exists according to LDAP comparison semantics, the server may return an `attributeOrValueExists` error. For example, with an attribute using a case-insensitive matching rule, `Lan Nguyen` and `LAN NGUYEN` may be treated as the same value. This depends on each attribute's matching rule; do not apply a single string comparison rule to every attribute.

**A missing attribute differs from an empty string.** An entry may omit `mail` entirely. This is not the same state as a `mail` attribute containing an empty string; whether an empty value is accepted depends on syntax and schema. When no values remain, the attribute is typically removed from the entry.

A multi-valued attribute also does **not** mean "each value is a child object". For example, two email addresses are just two attribute values on the same entry. If each address needs its own metadata such as type, verification status, or validity period, the LDAP structure/schema must be designed accordingly.

## 5. Searching by a Value Within a Set

Suppose `mail` has two addresses as in the example. The LDAP filter:

```ldap
(mail=lan.work@example.org)
```

will match the entry if **at least one** `mail` value satisfies the attribute's matching rule. There is no need to write a special filter to "iterate over each element". Other examples:

| Filter | Meaning |
| --- | --- |
| `(mail=lan@example.org)` | Find entries having the matching `mail` value |
| `(mail=*)` | Find entries that possess the `mail` attribute |
| `(&(objectClass=inetOrgPerson)(mail=lan@example.org))` | Return only entries satisfying both conditions |

To match **either** address, use an OR filter with the `|` operator:

```ldap
(|(mail=lan@example.org)(mail=lan.work@example.org))
```

> Note: Matching results also depend on matching rules, access permissions, and server search configuration. The examples above use fixed values; with user input, use a safe filter-building API to handle special characters in LDAP filters.

## 6. Reading All Values with Spring LDAP

In Spring LDAP, `LdapTemplate` searches for entries, and `DirContextOperations` provides methods to read attributes. The following example assumes `LdapTemplate` is already configured with a `ContextSource` and base DN `dc=example,dc=org`:

```java
import java.util.Arrays;
import java.util.Collections;
import java.util.List;

import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

public class PeopleDirectory {
    private final LdapTemplate ldapTemplate;

    public PeopleDirectory(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<List<String>> findEmailValuesByUid(String uid) {
        return ldapTemplate.search(
            query().base("ou=people").where("uid").is(uid),
            (ContextMapper<List<String>>) context -> {
                DirContextOperations entry = (DirContextOperations) context;
                String[] mails = entry.getStringAttributes("mail");
                return mails == null
                    ? Collections.emptyList()
                    : Arrays.asList(mails);
            }
        );
    }
}
```

Explanation:

- `query().base("ou=people")` searches under the people branch, relative to the configured base DN. `where("uid").is(uid)` builds the condition from the input value using the query builder.
- `getStringAttributes("mail")` reads **all** values of the attribute as strings. This method is appropriate for `mail`; do not use it to interpret binary attributes such as `jpegPhoto`.
- If `mail` is absent, the example returns an empty list for that entry. Never assume an optional attribute is always present.
- The outer result is `List<List<String>>` because the search can return multiple entries; each inner list is the set of emails for **one entry**. Do not rely on the order of emails in the list.

For binary attributes, use an API that accesses values with the proper type (such as `byte[]`), rather than forcing everything to `String`. When mapping to a DTO, clearly distinguish single-valued fields from multi-valued fields (e.g., `String` vs. `List<String>`).

## 7. Adding, Removing, and Replacing Values: Understanding Update Scope

JNDI attribute modification operations are also invoked through `LdapTemplate`. When an entry already has two `mail` values, you can add **a new value**:

```java
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

import org.springframework.ldap.support.LdapUtils;

ldapTemplate.modifyAttributes(
    LdapUtils.newLdapName("uid=lan,ou=people"),
    new ModificationItem[] {
        new ModificationItem(
            DirContext.ADD_ATTRIBUTE,
            new BasicAttribute("mail", "lan.alt@example.org")
        )
    }
);
```

This code uses a DN **relative** to the configured base DN `dc=example,dc=org`. The prerequisites are that the schema allows adding the value and the bind account has permission to modify the entry.

If you only want to remove a specific value:

```java
ldapTemplate.modifyAttributes(
    LdapUtils.newLdapName("uid=lan,ou=people"),
    new ModificationItem[] {
        new ModificationItem(
            DirContext.REMOVE_ATTRIBUTE,
            new BasicAttribute("mail", "lan.work@example.org")
        )
    }
);
```

Distinguish the three modification types:

| JNDI Operation | Expected Effect |
| --- | --- |
| `ADD_ATTRIBUTE` with a value | Adds the value to the attribute if valid and not already present |
| `REMOVE_ATTRIBUTE` with a specific value | Removes only the specified value |
| `REPLACE_ATTRIBUTE` | Replaces the **entire set of values** of the attribute with the supplied values |

**Be careful with `REPLACE_ATTRIBUTE`:** if there were originally two emails and only one email is passed, the remaining email will be lost from the attribute. Similarly, removing an attribute **without specifying a concrete value** may delete the entire attribute. Be clear about whether the requirement is to "add an element", "remove an element", or "replace the entire set".

In real environments, LDAP writes should go over a TLS connection protecting credentials and data; the bind account should only be granted necessary permissions. If the server returns `attributeOrValueExists`, `constraintViolation`, `objectClassViolation`, or `insufficientAccessRights`, inspect existing values, schema, and ACLs accordingly rather than blindly overwriting data to bypass the error.

## 8. Common Misconceptions

| Misconception | Correct Understanding |
| --- | --- |
| Two `mail` lines in LDIF are two different attributes | They are two values of the same `mail` attribute |
| An attribute appearing once means `SINGLE-VALUE` | Cardinality is determined by the schema, not inferred from current data |
| The first value is the primary value | Multi-valued attributes do not guarantee ordering |
| A `mail` string can be comma-separated to store multiple emails | Each email is an independent value; a comma is just a character inside a string if syntax allows |
| Value comparisons are always case-sensitive | Comparison behavior is determined by the matching rule |
| `REPLACE_ATTRIBUTE` updates only one element | It can replace the entire value set, losing other values |
| Every attribute is a string | LDAP has multiple syntaxes, including binary values |
| `uid: lan` can be deleted even when the RDN is `uid=lan` | Naming attributes/values are tied to the DN; renaming an entry requires the proper operation |

## 9. Self-Check Exercise

Given the LDIF entry:

```ldif
dn: uid=minh,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: minh
cn: Minh Tran
cn: Tran Van Minh
sn: Tran
mail: minh@example.org
mail: minh.team@example.org
```

Try answering before checking the hints:

1. How many `cn` **values** and how many `mail` values does this entry have? How many distinct attribute types are present?
2. Can the filter `(mail=minh.team@example.org)` match this entry? Why?
3. If `mail` is updated using `REPLACE_ATTRIBUTE` with only `minh.new@example.org`, does `minh@example.org` remain?
4. Can we conclude that `uid` is a `SINGLE-VALUE` attribute type solely from the entry above?
5. In Spring LDAP, why should `mail` be read with `getStringAttributes`?

**Answers and Explanations:**

1. `cn` has 2 values; `mail` has 2 values. There are 5 attribute types: `objectClass`, `uid`, `cn`, `sn`, `mail`. `dn` is the distinguished name in LDIF, not counted as a regular entry attribute.
2. Yes, because the searched value is one element in the `mail` value set, assuming the server permits access and the matching rule applies.
3. No. Replacing the entire `mail` attribute with a new set containing only `minh.new@example.org` removes both old email addresses.
4. No. You must check the attribute type definition in the schema.
5. Because `mail` can have multiple values; reading a single value would miss data and there is no guarantee which value comes first.

## 10. Takeaways and References

An LDAP entry is identified by its DN and contains attributes. An **attribute type** describes the meaning, data type, and rules of the attribute; an **attribute value** is each concrete value. A multi-valued attribute holds a set of values with no guaranteed order. The schema determines which attributes are allowed on an entry, how values are compared, and whether an attribute is restricted by `SINGLE-VALUE`.

When using Spring LDAP, read all values using the appropriate API, construct filters via the query builder, and clearly distinguish **adding a value**, **removing a value**, and **replacing the entire attribute**. This provides the basis for upcoming lessons on schemas, filters, searching, ODM, and safe entry handling.

Further reading:

- [RFC 4512 — LDAP: Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512): entries, attributes, schema, and attribute types.
- [RFC 4517 — LDAP: Syntaxes and Matching Rules](https://www.rfc-editor.org/rfc/rfc4517): syntaxes and matching rules.
- [RFC 2849 — LDAP Data Interchange Format](https://www.rfc-editor.org/rfc/rfc2849): LDIF representation.
- [Spring LDAP Reference](https://docs.spring.io/spring-ldap/reference/): `LdapTemplate`, queries, and data mapping.
