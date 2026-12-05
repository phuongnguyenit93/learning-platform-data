# Single-Valued and Multivalued Attributes

## 1. Why Understand the Value Cardinality of an LDAP Attribute?

In **Spring Data LDAP**, a Java application manages users, groups, and objects in a **directory** through `LdapRepository`, Object-Directory Mapping (ODM), or `LdapTemplate`. Each entry has a **DN** (*distinguished name*), `objectClass` values, and attributes conforming to the LDAP schema. Unlike the mental model of a relational table column usually holding one value, **an LDAP attribute can hold multiple values**.

For example, an employee has two common names and two phone numbers:

```ldif
dn: uid=linh,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: linh
cn: Linh Nguyen
cn: Nguyen Thu Linh
sn: Nguyen
telephoneNumber: +84 28 5555 0101
telephoneNumber: +84 90 123 4567
mail: linh@example.org
```

The repeated `cn:` and `telephoneNumber:` lines in LDIF are **values of the same attribute**, not two entries and not two duplicate-named columns. Conversely, an attribute defined in the schema as **`SINGLE-VALUE`** cannot hold two values, even if Java declares the field as a `List`.

If misunderstood, an application can easily:

- Call `getStringAttribute("cn")` and silently discard the other names.
- Use `REPLACE_ATTRIBUTE` when only intending to add a phone number, wiping out existing numbers.
- Send two values to a single-valued attribute and be rejected by the server.
- Confuse `MUST` in `objectClass` with `SINGLE-VALUE` in `attributeTypes`.
- Rely on an ordered list for LDAP data that is normally treated as an **unordered set of values**.
- Accidentally remove other members when updating a group's `member` attribute.

### Learning Objectives

After this lesson, you will be able to distinguish single-valued and multivalued attributes per schema, locate and read `SINGLE-VALUE` definitions on the server, explain the meaning of `MUST`/`MAY`, map to Java with appropriate data types, safely use `ADD_ATTRIBUTE`/`REPLACE_ATTRIBUTE`/`REMOVE_ATTRIBUTE`, read all values with Spring LDAP, write queries, and test schema violation cases.

## 2. Two Important Concepts: Attribute Type and Attribute Values

An **attribute type** defines an attribute's characteristics: name or OID, syntax, matching rules, single-valued/multivalued nature, and other constraints. An **attribute instance** in an entry holds the concrete values of that attribute type.

```text
SCHEMA
  attributeTypes
    cn                 -> allows multiple values
    telephoneNumber    -> allows multiple values
    createTimestamp    -> SINGLE-VALUE, operational
             |
             v
ENTRY: uid=linh,ou=people,dc=example,dc=org
  cn                  = { "Linh Nguyen", "Nguyen Thu Linh" }
  telephoneNumber     = { "+84 28 ...", "+84 90 ..." }
  createTimestamp     = "20261126091000Z" (if published by the server)
```

Per **RFC 4512**, an attribute type **can be multivalued** by default; if the attribute type definition declares `SINGLE-VALUE`, an instance of that attribute in an entry is limited to **at most one value**.

### 2.1. What Does Single-Valued Mean?

A **single-valued** attribute has **at most one value** in an entry:

```text
entry:
  someSingleValue = A            -> valid, if schema permits the attribute
  someSingleValue = { A, B }     -> invalid due to exceeding cardinality
  someSingleValue absent         -> may be valid if not required by objectClass
```

`SINGLE-VALUE` **does not mean the attribute must always be present**. To know whether it is required, check `MUST`/`MAY` on the `objectClass` and related schema rules.

### 2.2. What Does Multivalued Mean?

A **multivalued** attribute can hold multiple values in the same entry:

```text
telephoneNumber = {
  "+84 28 5555 0101",
  "+84 90 123 4567"
}
```

An attribute **allowed to be multivalued** can still have **just one value** or be absent if permitted by the schema. The key point is that the attribute type is capable of holding more than one value, not that it must have at least two.

The values of a typical LDAP attribute are treated as **a set**, with no guaranteed business ordering. Therefore, two results containing the same set of values in different return orders should be treated as equivalent at the business layer.

### 2.3. Duplicate Values

An LDAP attribute is not a list that allows arbitrary duplicates. The server evaluates whether two values are equivalent using the **equality matching rule** declared in the schema, when one exists. For example, an attribute using `caseIgnoreMatch` may treat `"Linh Nguyen"` and `"LINH NGUYEN"` as equivalent after normalization rules.

Therefore:

- Do not use Java's `String.equals` as definitive proof that two LDAP values differ.
- `ADD_ATTRIBUTE` of a value equivalent to an existing value may be rejected with `attributeOrValueExists`.
- When the schema does not define an equality matching rule, operations/queries relying on value matching have special restrictions under RFC 4512; do not assume you can selectively delete a single value for every attribute type.
- Do not rely on the iteration order of `NamingEnumeration` or `List` to determine the “primary value” unless schema or business logic defines a selection rule.

## 3. Examples of Single-Valued and Multivalued Attributes

The list below illustrates common standard definitions. **A specific directory may have extended schemas, subtypes, or custom policies**; inspect actual definitions before writing.

| Attribute | Typical Cardinality | Meaning | Notes |
| --- | --- | --- | --- |
| `cn` (*commonName*) | **Multivalued** per RFC 4519 | One or more names of the object. | Even though `person` requires `cn`, the attribute can still hold multiple values. |
| `sn` (*surname*) | **Multivalued** per RFC 4519 | One or more surnames/family names. | `MUST sn` does not imply single-valued. |
| `telephoneNumber` | **Multivalued** per RFC 4519 | Contact phone numbers. | Add a single number with ADD rather than replacing the whole set if keeping old numbers. |
| `description` | **Multivalued** per RFC 4519 | Multiple descriptions/notes. | May be constrained to one value by the application itself. |
| `member` of `groupOfNames` | **Multivalued** | Member DNs of the group. | `member` is a required attribute of this objectClass. |
| `objectClass` | **Multivalued** | Object classes the entry belongs to. | An entry usually lists multiple classes along its inheritance chain. |
| `c` (*countryName*) | **SINGLE-VALUE** per RFC 4519 | Two-letter country code. | Usable only if permitted by the entry's schema/objectClass. |
| `createTimestamp` | **SINGLE-VALUE**, operational | Entry creation timestamp. | Server-managed, not a field for applications to write arbitrarily. |
| `modifyTimestamp` | **SINGLE-VALUE**, operational | Last modification timestamp. | Typically read-only; operational attributes must be requested explicitly. |
| `structuralObjectClass` | **SINGLE-VALUE**, operational | Entry's structural class. | Distinct from the multivalued `objectClass` attribute. |
| `uidNumber` in `posixAccount` | Typically **SINGLE-VALUE** per RFC 2307 schema | Numeric ID in a POSIX environment. | Requires an actual POSIX schema; do not assume every LDAP directory has this attribute. |

**Common pitfall:** in many applications, a user has **one** primary email and **one** login UID. That may simply be a **business rule**. Do not conclude that `mail` or `uid` is necessarily `SINGLE-VALUE` in every directory's schema just because the Java project uses `String`.

## 4. Distinguishing MUST/MAY from SINGLE-VALUE

An LDAP schema has **two independent axes**:

1. **Requirement:** `MUST` or `MAY`, declared in the **object class**.
2. **Maximum value count:** `SINGLE-VALUE` or multivalued, declared on the **attribute type**.

### 4.1. The 2 × 2 Matrix

| Attribute in objectClass | Attribute type | Valid value count in the normal case |
| --- | --- | --- |
| `MUST` | `SINGLE-VALUE` | **Exactly 1**; cannot be missing or have 2 values. |
| `MUST` | Multivalued | **At least 1**; can have multiple values. |
| `MAY` | `SINGLE-VALUE` | **0 or 1** value. |
| `MAY` | Multivalued | **0, 1, or more** values. |

This matrix assumes no extra constraints from subtypes, DIT content rules, matching rules, or server implementation specifics. It describes **baseline semantics**, not a guarantee that every value set passes all policies.

### 4.2. Example: objectClass person

Per RFC 4519, `person` is a structural object class with required attributes `cn` and `sn`:

```text
objectClass: person
MUST: ( sn $ cn )
MAY:  ( userPassword $ telephoneNumber $ seeAlso $ description )
```

This means:

- The entry must have **at least one** `cn` value and **at least one** `sn` value.
- `cn` and `sn` can still contain **multiple** values because their attribute type definitions permit multivaluedness.
- `telephoneNumber` is not required by `person`, but if present it can hold multiple values.
- You cannot remove the **last value** of `cn` or `sn` and leave a `person` entry invalid.

### 4.3. Example: groupOfNames

`groupOfNames` requires `cn` and `member`. `member` typically holds multiple DNs:

```ldif
dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: developers
member: uid=linh,ou=people,dc=example,dc=org
member: uid=an,ou=people,dc=example,dc=org
```

Removing An alone can succeed because Linh remains in the group. However, removing the last `member` value leaves the entry missing a `MUST` attribute, so a schema-enforcing directory may reject it. If the business domain needs empty groups, inspect **group types and schemas** that support them rather than trying to override policy for all groups.

### 4.4. Object Classes Do Not Create Cardinality on Their Own

Just because `inetOrgPerson` permits `mail` does not mean `mail` becomes `SINGLE-VALUE`. When an object class declares `MAY mail`, cardinality rules still come from the `mail` attribute type definition and related constraints. Likewise, `MUST cn` only requires `cn` to be present; it does not turn `cn` into a single-valued field.

## 5. Defining SINGLE-VALUE in a Schema

Per RFC 4512, an attribute type can have a description of the form:

```text
( OID
  NAME 'attributeName'
  DESC 'Description'
  EQUALITY matchingRule
  SYNTAX syntaxOid
  SINGLE-VALUE )
```

`SINGLE-VALUE` is a **present-or-absent** keyword in an attribute type definition; there is no `SINGLE-VALUE FALSE` syntax in this standard format. When `SINGLE-VALUE` is omitted, the attribute type is normally permitted to be multivalued.

### 5.1. Two Illustrative Definitions

The OIDs below are **mocked for reading syntax**. When designing a real schema, an organization must use a validly assigned OID branch; do not copy these example OIDs for deployment.

```text
# Employee code: single-valued
attributetype ( 1.3.6.1.4.1.55555.1.1
  NAME 'appEmployeeCode'
  DESC 'Business employee code'
  EQUALITY caseExactMatch
  SYNTAX 1.3.6.1.4.1.1466.115.121.1.15
  SINGLE-VALUE )

# Business labels: multivalued (no SINGLE-VALUE)
attributetype ( 1.3.6.1.4.1.55555.1.2
  NAME 'appLabel'
  DESC 'Labels associated with an entry'
  EQUALITY caseIgnoreMatch
  SYNTAX 1.3.6.1.4.1.1466.115.121.1.15 )
```

Explanation:

| Component | Meaning |
| --- | --- |
| OID | Identifies the attribute type in the schema. |
| `NAME` | Convenient name to refer to the attribute. |
| `EQUALITY` | Equality matching rule, affecting duplicates and filters. |
| `SYNTAX` | Value type; OID `1.3.6.1.4.1.1466.115.121.1.15` is Directory String. |
| `SINGLE-VALUE` | Limits the attribute in an entry to at most one value. |

An attribute type definition **does not grant permission by itself** to use it on an entry. To place `appEmployeeCode` and `appLabel` on an entry, an object class or schema rules must permit them—for example, an auxiliary class properly provisioned by an administrator.

### 5.2. Combining with an Illustrative objectClass

```text
# Illustrative only; installation syntax depends on the directory.
objectclass ( 1.3.6.1.4.1.55555.2.1
  NAME 'appEmployeeAux'
  SUP top
  AUXILIARY
  MAY ( appEmployeeCode $ appLabel ) )
```

When an entry is permitted to use `appEmployeeAux`, `appEmployeeCode` may be absent (`MAY`), but if present it can have only **one** value (`SINGLE-VALUE`). `appLabel` is also `MAY`, yet when present it can hold multiple values.

**Do not modify a production schema from a Spring Boot application.** Schema changes can affect the entire directory, replication, ACL policies, and integrated systems. Test, allocate OIDs, and check compatibility under server administration procedures.

## 6. How to Check Real Cardinality on an LDAP Server?

**The ultimate source of truth is the schema of the server** storing the entry. Spring annotations or Java field types do not replace this definition.

### 6.1. Finding subschemaSubentry

Many LDAP servers expose the `subschemaSubentry` operational attribute, pointing to the entry containing schema descriptions. Depending on the server, you can query an entry or the Root DSE:

```bash
# Check subschemaSubentry for a specific entry:
ldapsearch -LLL -x \
  -H "ldaps://ldap.example.org:636" \
  -D "uid=svc-reader,ou=service-accounts,dc=example,dc=org" -W \
  -b "uid=linh,ou=people,dc=example,dc=org" -s base \
  "(objectClass=*)" subschemaSubentry
```

Expect a value such as `subschemaSubentry: cn=Subschema`, though **the real DN must come from the response**, not be hardcoded. Some directories restrict reading metadata or have multiple schema subentries, so receiving no response does not mean LDAP skips schema checks.

### 6.2. Reading attributeTypes and objectClasses

Once you know the real subschema DN:

```bash
ldapsearch -LLL -x \
  -H "ldaps://ldap.example.org:636" \
  -D "uid=svc-schema-reader,ou=service-accounts,dc=example,dc=org" -W \
  -b "cn=Subschema" -s base \
  "(objectClass=subschema)" attributeTypes objectClasses
```

Replace `cn=Subschema` with **the DN returned by the server in the previous step**, if different. `attributeTypes` and `objectClasses` are usually very large; during diagnosis, filter the retrieved output to inspect definitions for `cn`, `telephoneNumber`, `member`, or custom attributes.

When reading an attribute type description:

1. Find the `NAME`/OID of the attribute.
2. Look for `SINGLE-VALUE` in that definition or check inheritance if the attribute inherits from a supertype.
3. Verify `SYNTAX` and `EQUALITY`, as value types and matching can differ from Java.
4. Check `objectClasses` to see whether the entry is allowed (`MAY`) or required (`MUST`) to carry the attribute.
5. Check the bind account's ACLs; lacking permission to read the schema is not proof that no schema exists.

### 6.3. Comparing Against Existing Data

```bash
ldapsearch -LLL -x \
  -H "ldaps://ldap.example.org:636" \
  -D "uid=svc-reader,ou=service-accounts,dc=example,dc=org" -W \
  -b "uid=linh,ou=people,dc=example,dc=org" -s base \
  "(objectClass=*)" dn cn sn telephoneNumber mail
```

Seeing multiple `telephoneNumber:` lines for the same entry proves that the entry currently holds multiple values. However, if the result shows only one line, you **cannot conclude** the attribute is single-valued; check the schema. The LDAP server may also hide some values via ACLs.

## 7. Reading Multivalued Data with JNDI

`javax.naming.directory.Attributes` maps attribute names to `Attribute`. `Attribute.get()` retrieves only one value, whereas `Attribute.getAll()` is used to read **all of them**.

### 7.1. Reading All Values Completely

```java
import java.util.LinkedHashSet;
import java.util.Set;
import javax.naming.NamingEnumeration;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;

public final class LdapAttributeValues {
    private LdapAttributeValues() {}

    public static Set<String> strings(Attributes attrs, String name)
            throws NamingException {
        Attribute attribute = attrs.get(name);
        if (attribute == null) {
            return Set.of();
        }

        Set<String> result = new LinkedHashSet<>();
        NamingEnumeration<?> values = attribute.getAll();
        try {
            while (values.hasMore()) {
                Object value = values.next();
                if (!(value instanceof String text)) {
                    throw new IllegalArgumentException(
                        "Attribute does not contain String: " + name
                    );
                }
                result.add(text);
            }
        } finally {
            values.close();
        }
        return result;
    }
}
```

`LinkedHashSet` preserves the order **received during that read**, yet **LDAP does not guarantee that order is fixed**. If the API needs consistent display order, sort after reading according to your own business rules.

For binary attributes like `jpegPhoto` or `objectGUID` in some directories, the data type may be `byte[]` rather than `String`. Do not force every attribute into `Set<String>` without checking the schema.

### 7.2. Avoid `get()` When Multiple Values Are Needed

```java
// Gets only one value; unsuitable if all phone numbers are needed.
String onePhone =
    (String) attrs.get("telephoneNumber").get();

// Read all values, checking for absent attribute:
Set<String> allPhones =
    LdapAttributeValues.strings(attrs, "telephoneNumber");
```

If you call `get()` on a multivalued attribute, the returned value must not be interpreted automatically as the “primary phone.” The LDAP schema does not define the “first value” as primary.

### 7.3. BasicAttribute Supports Multiple Values

```java
import javax.naming.directory.Attribute;
import javax.naming.directory.BasicAttribute;

Attribute phones = new BasicAttribute("telephoneNumber");
phones.add("+84 28 5555 0101");
phones.add("+84 90 123 4567");
```

This is still a **Java object**, not yet written to the directory. In particular, the constructor `new BasicAttribute("telephoneNumber", true)` takes a boolean specifying **Java collection ordering**, **not** a switch enabling `SINGLE-VALUE` in the schema. Server-side cardinality is still governed by the schema.

## 8. Reading Multivalued Data with Spring LDAP LdapTemplate

With Spring Boot and `spring-boot-starter-data-ldap`, example configuration:

```yaml
spring:
  ldap:
    urls: ${LDAP_URL:ldaps://ldap.example.org:636}
    base: dc=example,dc=org
    username: ${LDAP_BIND_DN}
    password: ${LDAP_BIND_PASSWORD}
```

The examples use DNs **relative to** `ContextSource.base=dc=example,dc=org`. Do not repeat `dc=example,dc=org` in `LdapTemplate` arguments when the base is already configured.

### 8.1. Searching by UID and Returning All Phone Numbers

```java
package com.example.directory;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

import java.util.List;
import java.util.Set;
import javax.naming.directory.Attributes;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.stereotype.Service;

@Service
public class PersonPhonesQuery {
    private final LdapTemplate ldap;

    public PersonPhonesQuery(LdapTemplate ldap) {
        this.ldap = ldap;
    }

    public List<PersonPhones> findByUid(String uid) {
        return ldap.search(
            query()
                .base("ou=people")
                .attributes("uid", "telephoneNumber")
                .where("uid").is(uid),
            (AttributesMapper<PersonPhones>) attrs ->
                new PersonPhones(
                    value(attrs, "uid"),
                    LdapAttributeValues.strings(
                        attrs, "telephoneNumber")
                )
        );
    }

    private static String value(Attributes attrs, String name)
            throws javax.naming.NamingException {
        var attribute = attrs.get(name);
        return attribute == null ? null : (String) attribute.get();
    }

    public record PersonPhones(String uid, Set<String> phoneNumbers) {}
}
```

Explanation:

- `.base("ou=people")` and `.where("uid").is(uid)` create a clearly scoped query, escaping filter values using the Spring LDAP API.
- `.attributes(...)` acts as a projection, avoiding fetching unnecessary attributes.
- The mapper calls `getAll()` indirectly, preserving all `telephoneNumber` values.
- `Set<String>` reasonably represents the value set; it can be sorted to return a stable DTO.
- If read permission is missing for an attribute, LDAP may omit it; `Set.of()` in the mapper then represents **the observable values**, not proof that the attribute is absent on the server.

**Distinguish outcomes:** finding no matching UID returns an empty list, whereas a matching entry without phone numbers yields an empty `phoneNumbers` set. Do not turn connection or ACL errors into “no phone numbers.”

### 8.2. DirContextOperations Offers Quick Access With a Trap

`LdapTemplate.lookupContext(Name)` returns `DirContextOperations`. Spring LDAP provides:

```java
import javax.naming.Name;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.support.LdapNameBuilder;

Name dn = LdapNameBuilder.newInstance("ou=people")
    .add("uid", "linh")
    .build();

DirContextOperations entry = ldapTemplate.lookupContext(dn);

// Only one value; do not treat as the "primary" value.
String first = entry.getStringAttribute("telephoneNumber");

// All string values returned by the directory.
String[] everyPhone =
    entry.getStringAttributes("telephoneNumber");
```

`getStringAttribute` can return a single value from a multivalued set, while `getStringAttributes` retrieves all String values. When an attribute is absent, check for `null`/empty according to the API used before processing.

## 9. Writing Data: ADD, REPLACE, and REMOVE Are Not Equivalent

At the JNDI level, LDAP Modify uses `ModificationItem` with three constants:

- `DirContext.ADD_ATTRIBUTE`: adds values while keeping existing values.
- `DirContext.REPLACE_ATTRIBUTE`: replaces the **entire** set of values for the attribute.
- `DirContext.REMOVE_ATTRIBUTE`: removes specific listed values, or removes the entire attribute when no values are listed.

Suppose `telephoneNumber = {A, B}`:

| Operation | Expected Result |
| --- | --- |
| `ADD_ATTRIBUTE` add C | `{A, B, C}` |
| `REPLACE_ATTRIBUTE` with C | `{C}` |
| `REMOVE_ATTRIBUTE` value B | `{A}` |
| `REMOVE_ATTRIBUTE` with no values specified | Attribute no longer exists |
| `REPLACE_ATTRIBUTE` with empty set | Attribute no longer exists per LDAP Modify |

Note: for a `MUST` attribute like `cn` or `sn` in a `person` entry, deleting the **last** value violates the schema and may be rejected by the server.

### 9.1. Example of an Accurate Update Service

```java
package com.example.directory;

import java.util.Collection;
import java.util.Objects;
import javax.naming.Name;
import javax.naming.directory.Attribute;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Service;

@Service
public class PersonPhonesWriter {
    private final LdapTemplate ldap;

    public PersonPhonesWriter(LdapTemplate ldap) {
        this.ldap = ldap;
    }

    public void addPhone(String uid, String phone) {
        modify(userDn(uid), DirContext.ADD_ATTRIBUTE,
            new BasicAttribute("telephoneNumber",
                Objects.requireNonNull(phone)));
    }

    public void removeOnePhone(String uid, String phone) {
        modify(userDn(uid), DirContext.REMOVE_ATTRIBUTE,
            new BasicAttribute("telephoneNumber",
                Objects.requireNonNull(phone)));
    }

    public void replaceAllPhones(
            String uid, Collection<String> phones) {
        Objects.requireNonNull(phones);
        Attribute replacement = new BasicAttribute("telephoneNumber");
        for (String phone : phones) {
            replacement.add(Objects.requireNonNull(phone));
        }
        modify(userDn(uid), DirContext.REPLACE_ATTRIBUTE, replacement);
    }

    private Name userDn(String uid) {
        return LdapNameBuilder.newInstance("ou=people")
            .add("uid", Objects.requireNonNull(uid))
            .build();
    }

    private void modify(Name dn, int operation, Attribute values) {
        ModificationItem item =
            new ModificationItem(operation, values);
        ldap.modifyAttributes(dn, new ModificationItem[] {item});
    }
}
```

The illustrative code omits Bean Validation and authorization policies. When deploying an API, validate phone number formats, caller permissions, and count limits, and never allow an HTTP client to specify arbitrary attribute names or Modify operation codes. Do not write to production LDAP in practice exercises.

### 9.2. Pitfall When Replacing the Entire Set

```text
Initially telephoneNumber = {A, B}

Business request: add C

RIGHT: ADD_ATTRIBUTE     C   => {A, B, C}
WRONG: REPLACE_ATTRIBUTE C   => {C}
                                 loses A and B
```

For group `member` values, the same mistake can revoke access for existing members, causing far greater impact than losing a phone number. When adding just one value, do not read the whole set and issue a REPLACE unless full replacement is truly required.

### 9.3. Operations Are Not Always Idempotent

`ADD_ATTRIBUTE` on an existing value can return `attributeOrValueExists`, and `REMOVE_ATTRIBUTE` on a nonexistent value can return `noSuchAttribute`. After a network error, the client may not know whether the server applied the Modify; re-read the state and decide whether to retry based on the **desired business outcome**, rather than retrying blindly forever.

## 10. Updating Multivalued Attributes with DirContextOperations

Spring LDAP supports delta tracking on a fetched entry:

```java
import javax.naming.Name;
import org.springframework.ldap.core.DirContextOperations;

DirContextOperations entry = ldapTemplate.lookupContext(userDn);

// Add a value to the set:
entry.addAttributeValue("telephoneNumber", "+84 90 123 4567");

// Or remove a single value:
// entry.removeAttributeValue("telephoneNumber", "+84 28 5555 0101");

ldapTemplate.modifyAttributes(entry);
```

`DirContextOperations.addAttributeValue`/`removeAttributeValue` update the data on the context object, and `modifyAttributes(entry)` generates the update request. When using `addAttributeValue`, Spring LDAP has a mechanism to avoid adding identical duplicates in the context, but the server still makes the final equality/schema decision.

### 10.1. setAttributeValue and setAttributeValues

```java
DirContextOperations entry = ldapTemplate.lookupContext(userDn);

// Set the attribute with a single value (not "add"):
entry.setAttributeValue("telephoneNumber", "+84 90 123 4567");

// Set the entire value set; order has no default significance:
entry.setAttributeValues("telephoneNumber", new String[] {
    "+84 28 5555 0101",
    "+84 90 123 4567"
});

ldapTemplate.modifyAttributes(entry);
```

Per the Spring LDAP API, `setAttributeValues(name, values)` ignores value order by default when computing diffs. If passed an empty array or `null`, this API may **remove the attribute** rather than creating an attribute with an empty list. Do not use it with required `cn`/`sn` if the result would leave the entry missing a required attribute.

**Note on the example:** the two calls `setAttributeValue` and `setAttributeValues` only illustrate API choices; the second call determines the final value set. In real code, pick **one** clear business intent instead of calling both back-to-back.

### 10.2. Comparing Ways to Adjust a Set

| Intent | `DirContextOperations` Usage |
| --- | --- |
| Get one observed value | `getStringAttribute(name)` |
| Read all String values | `getStringAttributes(name)` |
| Add a value | `addAttributeValue(name, value)` |
| Remove a value | `removeAttributeValue(name, value)` |
| Replace the entire set | `setAttributeValues(name, values)` |
| Assign a single value | `setAttributeValue(name, value)` |

For concurrent scenarios, reading a context and then updating it can cause race conditions; if the requirement is only to ADD/REMOVE a single value, sending `ModificationItem[]` directly is sometimes easier to control than rewriting an entire old snapshot.

## 11. LDAP Repository and ODM: String or Collection?

Spring LDAP ODM maps attributes to Java fields via `@Attribute`, and Spring Data LDAP repositories manage entities via `LdapRepository`. When an attribute is multivalued, the mapping should **preserve all required values**.

### 11.1. User With Multiple Phone Numbers

Model template:

```java
import java.util.Set;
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
    private Set<String> commonNames;

    @Attribute(name = "sn")
    private Set<String> surnames;

    @Attribute(name = "telephoneNumber")
    private Set<String> phoneNumbers;

    public DirectoryPerson() {}
    // Appropriate getters/setters are added in the project.
}
```

`Set<String>` matches the unordered-set semantics of `cn`/`sn`/`telephoneNumber`. The actual ODM version in use must support the chosen collection type; check the documentation and integration-test the mapping, especially for binary attributes or special subtypes.

**Do not force the business model** to display two names or two phone numbers. If the product wants one `displayName` or `primaryPhone`, select a value according to explicit business rules and store an additional mapping/attribute when needed, instead of arbitrarily picking the “first element” from LDAP.

### 11.2. Group With Multiple DNs

An example supported by Spring LDAP ODM is a collection of `javax.naming.Name`:

```java
import java.util.Set;
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.DnAttribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=groups",
    objectClasses = {"top", "groupOfUniqueNames"}
)
public class DirectoryGroup {
    @Id
    private Name dn;

    @DnAttribute(value = "cn", index = 0)
    @Attribute(name = "cn")
    private String name;

    @Attribute(name = "uniqueMember")
    private Set<Name> members;

    public DirectoryGroup() {}

    public Name getDn() { return dn; }
    public void setDn(Name dn) { this.dn = dn; }
    public String getName() { return name; }
    public void setName(String name) { this.name = name; }
    public Set<Name> getMembers() { return members; }
    public void setMembers(Set<Name> members) {
        this.members = members;
    }
}
```

`groupOfUniqueNames` and `uniqueMember` differ from `groupOfNames` and `member`, yet both illustrate DN-valued multivalued attributes. Spring LDAP ODM supports comparing `Name` values by DN semantics when computing diffs; this avoids naive comparisons based on DN string escaping or casing.

Do not treat `@Id` as a numeric key. The DN type in ODM is `javax.naming.Name`; `@DnAttribute` helps compute RDN components, not govern the cardinality of an independent attribute.

### 11.3. Repositories Do Not Replace the Schema

```java
import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository
        extends LdapRepository<DirectoryPerson> {
}
```

A repository can `save(entity)`, `findById(Name)`, and `delete(entity)`. However, `save` is not allowed to write two values into a `SINGLE-VALUE` attribute just because the Java field is a `Set`; the server may reject it.

For requirements to **add/remove a single member** in a group, consider `LdapTemplate.modifyAttributes` and explicit delta operations instead of rewriting the whole collection by default when multiple actors edit the group concurrently.

## 12. Querying by One Value in a Multivalued Attribute

An LDAP equality filter can match an entry if **at least one value** of the attribute satisfies the condition, when the attribute has an appropriate equality matching rule.

Example:

```ldif
dn: uid=linh,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: linh
cn: Linh Nguyen
cn: Nguyen Thu Linh
sn: Nguyen
telephoneNumber: +84 28 5555 0101
telephoneNumber: +84 90 123 4567
```

Searching by one name:

```text
(cn=Linh Nguyen)
```

The entry can be returned because **one** `cn` value matches, even though the attribute holds another value as well. The presence filter `(telephoneNumber=*)` checks whether the attribute is present, **not** that it holds only one value.

With multiple conditions:

```text
(&(cn=Linh Nguyen)(cn=Nguyen Thu Linh))
```

Under AND filter semantics, each assertion can be satisfied by **different values** within the same multivalued attribute. Do not misinterpret this condition as requiring a single value to equal two different strings simultaneously.

### 12.1. Safe Spring LDAP Querying

```java
import static org.springframework.ldap.query.LdapQueryBuilder.query;

var ldapQuery = query()
    .base("ou=people")
    .where("telephoneNumber").is(phoneInput);

var users = ldapTemplate.search(
    ldapQuery,
    (org.springframework.ldap.core.AttributesMapper<String>) attrs ->
        (String) attrs.get("uid").get()
);
```

`LdapQueryBuilder` encodes filter values according to LDAP rules. Never concatenate user input as `"(telephoneNumber=" + phoneInput + ")"`, because `*`, `(`, `)`, and backslashes can alter the filter's meaning.

**Filter escaping is not the same as DN escaping.** If you need to turn a UID value into an RDN, use `LdapNameBuilder.add("uid", uid)`; if you need to search by an attribute, use the query builder.

### 12.2. Do Not Guess Result or Attribute Ordering

Even if a search returns entries in some order, the values inside `telephoneNumber` have no intrinsic “work first, mobile second” order. If the application needs to distinguish primary/secondary numbers, design extra metadata or separate attributes supported by the schema and business logic.

## 13. Distinguishing a Multivalued Attribute from a Multi-Valued RDN

A **DN** is an entry's identifying path, composed of **RDNs**. One RDN can contain **multiple attribute-value assertions** (*multi-valued RDN*), for example:

```text
cn=Linh Nguyen+uid=linh,ou=people,dc=example,dc=org
^^^^^^^^^^^^^^^^^^^^^^^
    the SAME RDN with two AVAs
```

This is **not** an example of a `cn` attribute having two values. A multi-valued RDN means **one naming component** is formed from two attribute/value pairs; a multivalued attribute means **one attribute type in an entry** holds multiple values.

Conversely:

```ldif
dn: uid=linh,ou=people,dc=example,dc=org
cn: Linh Nguyen
cn: Nguyen Thu Linh
```

shows a multivalued `cn` attribute, while the entry's RDN is simply `uid=linh`.

To handle DNs containing commas, plus signs, or escapable characters, use `LdapNameBuilder` or `javax.naming.ldap.LdapName`; never use `String.split(",")`. When changing a value participating in the RDN, you may need a **Modify DN/rename** operation rather than an arbitrary `REPLACE_ATTRIBUTE`.

## 14. Common Schema Errors When Updating Cardinality

The LDAP server is the final authority confirming changes. A valid Java request can still be rejected by the schema or ACLs.

| Case | Common LDAP Result Code | Cause |
| --- | --- | --- |
| Adding a second value to a `SINGLE-VALUE` attribute | `19 — constraintViolation` or server-specific schema error | Exceeds cardinality limit. |
| `ADD_ATTRIBUTE` for an existing/equivalent value | `20 — attributeOrValueExists` | Value set disallows duplicates per equality rule. |
| `REMOVE_ATTRIBUTE` for a nonexistent value | `16 — noSuchAttribute` | Requesting removal of data that does not exist. |
| Deleting the last value of `MUST cn` or `MUST sn` | `65 — objectClassViolation` | Entry no longer satisfies required constraint. |
| Attribute not in schema | `17 — undefinedAttributeType` | Unknown attribute type. |
| Attribute not permitted by object classes | `65 — objectClassViolation` | Passing an attribute outside the allowed set. |
| Value has invalid syntax | `21 — invalidAttributeSyntax` | Data violates format declared by schema. |
| Bind account lacks write permission | `50 — insufficientAccessRights` | ACL blocks Modify. |
| Entry DN does not exist or wrong base | `32 — noSuchObject` | Incorrect target/renamed DN or deleted entry. |
| Connection/TLS error | May have no LDAP result code | Network/certificate issue or server unavailable. |

Never resolve cardinality errors by switching to an admin account or disabling schema validation. Inspect the attribute type, `objectClass`, current value count, Modify type, and server permissions.

### 14.1. Java `String` Type Does Not Make LDAP `SINGLE-VALUE`

```java
@Attribute(name = "telephoneNumber")
private String telephoneNumber;
```

A `String` field in ODM indicates that **the application only stores one value in the model**, without altering the directory schema. When LDAP has multiple phone numbers, this mapping can lose information or pick one value with no ordering guarantee. If the business requires preserving every number, use an appropriate collection and integration tests.

### 14.2. Java `Set` Type Does Not Make a Single-Valued Attribute Multivalued

```java
@Attribute(name = "appEmployeeCode")
private Set<String> employeeCodes;
```

If `appEmployeeCode` is `SINGLE-VALUE` in the schema, the server will still reject two distinct codes. The right fix is aligning the model with the schema or adjusting **the schema design through administrative workflows**, not ignoring the error.

## 15. Atomicity, Concurrency, and Data Loss Risks

### 15.1. One LDAP ModifyRequest Is Atomic

Per RFC 4511, changes inside **a single** ModifyRequest must be applied in order and atomically on the target entry.

```java
ModificationItem[] changes = {
    new ModificationItem(
        DirContext.REPLACE_ATTRIBUTE,
        new BasicAttribute("mail", "linh.new@example.org")
    ),
    new ModificationItem(
        DirContext.ADD_ATTRIBUTE,
        new BasicAttribute("telephoneNumber", "+84 90 123 4567")
    )
};

ldapTemplate.modifyAttributes(userDn, changes);
```

If one change in the request is rejected by the schema, the server must not apply half of that request's changes. However, **two separate Modify requests do not form an ACID transaction by default**, even with `@Transactional` on a Java service.

### 15.2. Lost Update When Overwriting the Entire Set

```text
Initially member = {Linh, An}

Client A reads member = {Linh, An}, wants to remove An
Client B adds Minh via ADD_ATTRIBUTE -> {Linh, An, Minh}
Client A REPLACE_ATTRIBUTE {Linh}     -> {Linh}

Result: Minh is also lost, even though A did not intend to remove Minh.
```

If you only want to remove An, use `REMOVE_ATTRIBUTE("member", DN_An)` instead of reading the whole set and issuing REPLACE. This reduces overwrite risks, though it does not turn LDAP Modify into a multi-entry isolated transaction; concurrency rules and server-dependent controls must still be considered.

### 15.3. Retry Policy When Request Outcome Is Unknown

After a timeout error, the server may have executed the ADD or REMOVE while the client never received the response. Retrying ADD can report a duplicate value; retrying REMOVE can report a missing attribute. Therefore:

1. Verify actual state over a reliable connection.
2. Compare against the **desired business state**.
3. Retry only when truly needed, with bounded attempts and result logging.
4. Do not treat a value's absence in a response as proof the server deleted it: read ACLs can hide values.

## 16. Testing Single-Valued/Multivalued Behavior on a Real Directory

Unit tests with mocks verify Java logic, yet **do not prove real schema behavior**. You need integration tests on a test directory with OU `ou=people`, the `inetOrgPerson` schema, and an account permitted to perform CRUD. Never run ADD/REMOVE/REPLACE experiments on production data.

### 16.1. Test Matrix

| Test | Initial Data | Operation | Expected Result |
| --- | --- | --- | --- |
| Create multivalued attribute | No `telephoneNumber` | ADD A | Has A. |
| Add a second value | `{A}` | ADD B | Has `{A,B}`. |
| Read all values | `{A,B}` | `getAll()`/`getStringAttributes()` | Returns both A and B, regardless of order. |
| Duplicate ADD | `{A,B}` | ADD A | Server may report duplicate per schema. |
| REMOVE one value | `{A,B}` | REMOVE B | Only A remains. |
| Full-set REPLACE | `{A,B}` | REPLACE C | Only C remains. |
| Delete entire optional attribute | `{C}` | REMOVE with no value | Attribute no longer present. |
| Delete last value of `cn` | `cn={A}` | REMOVE A | Rejected by schema. |
| Custom `SINGLE-VALUE` attribute | `appEmployeeCode={X}` | ADD Y | Rejected due to cardinality. |
| Combine two changes, one invalid | Valid entry | REPLACE mail and duplicate ADD | Whole request fails; mail unchanged. |
| Group membership | `member={Linh,An}` | ADD Minh | All three DNs present; existing members preserved. |
| Concurrent editors | `member={Linh,An}` | A/B edit concurrently | Do not assume all REPLACEs are safe; test for lost updates. |

### 16.2. Java 17 + Spring LDAP Integration Test

Example creating a test entry with a random UID, adding two phone numbers, reading back the set, and cleaning up:

```java
package com.example.directory;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.Set;
import java.util.UUID;
import javax.naming.Name;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

@SpringBootTest
class MultiValueAttributeIT {

    @Autowired
    private LdapTemplate ldap;

    @Test
    void keepsBothPhoneNumbersAndRemovesOnlyOne() {
        String uid = "lab" + UUID.randomUUID().toString()
            .replace("-", "").substring(0, 10);
        Name dn = LdapNameBuilder.newInstance("ou=people")
            .add("uid", uid)
            .build();

        Attributes attrs = new BasicAttributes(true);
        Attribute classes = new BasicAttribute("objectClass");
        classes.add("top");
        classes.add("person");
        classes.add("organizationalPerson");
        classes.add("inetOrgPerson");
        attrs.put(classes);
        attrs.put("uid", uid);
        attrs.put("cn", "Lab " + uid);
        attrs.put("sn", "Test");

        boolean created = false;
        try {
            ldap.bind(dn, null, attrs);
            created = true;

            modify(dn, DirContext.ADD_ATTRIBUTE,
                new BasicAttribute("telephoneNumber", "+84 28 1111"));
            modify(dn, DirContext.ADD_ATTRIBUTE,
                new BasicAttribute("telephoneNumber", "+84 90 2222"));

            assertThat(readPhones(dn)).containsExactlyInAnyOrder(
                "+84 28 1111", "+84 90 2222"
            );

            modify(dn, DirContext.REMOVE_ATTRIBUTE,
                new BasicAttribute("telephoneNumber", "+84 28 1111"));
            assertThat(readPhones(dn)).containsExactly("+84 90 2222");
        } finally {
            if (created) {
                ldap.unbind(dn);
            }
        }
    }

    private void modify(Name dn, int type, Attribute attribute) {
        ldap.modifyAttributes(dn, new ModificationItem[] {
            new ModificationItem(type, attribute)
        });
    }

    private Set<String> readPhones(Name dn) {
        return ldap.lookup(dn,
            (AttributesMapper<Set<String>>) attrs ->
                LdapAttributeValues.strings(attrs, "telephoneNumber")
        );
    }
}
```

`LdapAttributeValues` is the helper from Section 7; when placing into a real project, import the right package. The test assumes the directory allows creating/deleting `inetOrgPerson` and `telephoneNumber` per schema, the test account has permissions, and the LDAPS/StartTLS URL is configured properly. If the server disconnects during `finally`, cleanup may fail: clean up fixtures in the test environment.

### 16.3. How to Test Single-Valued Behavior Properly?

Do not use `createTimestamp` to test writing two values just to demonstrate `SINGLE-VALUE`: it is a server-managed operational attribute, so the error may be **NO-USER-MODIFICATION** rather than cardinality.

To verify cardinality in isolation, use a **custom attribute** declared `SINGLE-VALUE` in the test schema and **writable by the application**, such as `appEmployeeCode` in Section 5. Scenario:

1. Create an entry with a valid auxiliary object class and `appEmployeeCode=X`.
2. Send Modify ADD `appEmployeeCode=Y`.
3. Confirm the server rejects it and value X is preserved.
4. Try REPLACE with Y and confirm only Y remains.
5. Never alter a shared directory's schema just to run a test.

## 17. API Design and Safe Operations

A user-management REST API should **clearly define the intent of each operation**:

```text
GET    /users/{uid}/phone-numbers       -> read the set of numbers
POST   /users/{uid}/phone-numbers       -> add exactly one number
DELETE /users/{uid}/phone-numbers/...   -> remove exactly one number
PUT    /users/{uid}/phone-numbers       -> replace the entire set (if allowed)
```

If a full-replace PUT is provided, document its semantics and concurrent update conditions clearly for clients; never implement PUT as “append” and make the API unpredictable. For single-valued attributes like employee code, endpoints must validate that the value is **a single** scalar and reject lists.

### 17.1. Pre-Write Checklist

- [ ] Confirm the DN is right and `ContextSource`'s base DN is not duplicated.
- [ ] Check `attributeTypes` to see whether `SINGLE-VALUE` is set.
- [ ] Check `objectClasses` to see whether the attribute is `MUST` or `MAY`.
- [ ] Distinguish “allowed to have multiple values” from “currently has multiple values.”
- [ ] Do not assume LDAP value order reflects business order.
- [ ] Do not lose other values when adding or removing a single value.
- [ ] Do not use `getStringAttribute` to export a full multivalued attribute.
- [ ] Handle duplicates according to the LDAP server's matching rules.
- [ ] Validate data, size, value count, and attribute modification permissions.
- [ ] Use `LdapNameBuilder` to construct DNs and `LdapQueryBuilder` to build filters.
- [ ] Handle schema errors, ACL errors, network errors, and uncertain-state retries.
- [ ] Maintain integration tests and recovery procedures before modifying real data.

### 17.2. Data Security

Multivalued attributes can hold **group member DNs, emails, contact numbers, or sensitive details**. Return only authorized fields through DTOs, restrict bind account permissions by OU and attribute, use LDAPS/StartTLS with certificate verification, and avoid logging entire value sets.

In particular, `write member` permission on a group can control access grants in external systems; never grant a directory-reading API permission to update groups just because both use `LdapRepository`.

## 18. Exercises and Self-Check Questions

1. Explain why `MUST cn` on `person` does not mean `cn` is a single-valued attribute. Predict the result when an entry has two `cn` names.
2. Given `telephoneNumber={A,B}`, predict the state after: ADD C, REMOVE B, REPLACE X, and then REPLACE empty set; explain each step's change.
3. A Java entity has `@Attribute(name="telephoneNumber") String phone`. The directory stores three numbers. Identify the risk and rewrite the mapping/read API to preserve all values.
4. Given schema `appEmployeeCode SINGLE-VALUE` and multivalued `appLabel`, design an object class with `MAY` for both; how many values are allowed for each attribute?
5. Explain why `new BasicAttribute("cn", true)` does not force `cn` to be single-valued. What determines cardinality on the server?
6. Given a `groupOfNames` containing Linh and An, write `ModificationItem` operations to add Minh, remove An, and explain the risk of REPLACE on the whole `member` attribute.
7. Use `ldapsearch` to inspect `subschemaSubentry`, `attributeTypes`, and `objectClasses` on a test directory. Find one `SINGLE-VALUE` attribute and one multivalued attribute.
8. An ADD for a phone number returns `attributeOrValueExists` even though the two strings differ in case/whitespace. How does the server's matching rule affect this?
9. Compare the multivalued attribute `cn` with the multi-valued RDN `cn=Linh+uid=linh`. Are they the same concept?
10. Write an integration test proving `getAll()` returns both values, `get()` does not guarantee returning the “primary value,” and REMOVE of one value keeps the other intact.
11. When client A reads and then REPLACEs the entire `member` attribute while client B ADDs a new member, how can data be lost? Propose a safer replacement operation.
12. Why cannot `createTimestamp` be used for a two-value write test to accurately demonstrate a cardinality error?

## 19. References

- [RFC 4512 — LDAP Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512): attribute types, `SINGLE-VALUE`, schemas, operational attributes, and constraints.
- [RFC 4519 — LDAP Schema for User Applications](https://www.rfc-editor.org/rfc/rfc4519): `cn`, `sn`, `c`, `telephoneNumber`, `person`, and `groupOfNames`.
- [RFC 4511 — LDAP Protocol](https://www.rfc-editor.org/rfc/rfc4511): ModifyRequest add/delete/replace and result codes.
- [RFC 4517 — LDAP Syntaxes and Matching Rules](https://www.rfc-editor.org/rfc/rfc4517): value comparison and syntaxes.
- [RFC 2307 — Using LDAP as a Network Information Service](https://www.rfc-editor.org/rfc/rfc2307): POSIX attributes such as `uidNumber`.
- [Spring LDAP — Object-Directory Mapping](https://docs.spring.io/spring-ldap/reference/odm.html): `@Entry`, `@Id`, `@Attribute`, and mapping `Name` collections.
- [Spring LDAP API — LdapDataEntry](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/LdapDataEntry.html): `getStringAttributes`, `addAttributeValue`, `removeAttributeValue`, and `setAttributeValues`.
- [Spring LDAP — LdapTemplate](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/LdapTemplate.html): search, lookup, and modify.
- [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/): repositories, entity mapping, and CRUD.
- [Java SE 17 — Attribute](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/directory/Attribute.html) and [BasicAttribute](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/directory/BasicAttribute.html): value sets and JNDI behavior.
- [RFC 4514 — Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514) and [RFC 4515 — LDAP Filters](https://www.rfc-editor.org/rfc/rfc4515): DN/RDN semantics and filter escaping.
