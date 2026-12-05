# Attribute Aliases, Display Names, and Canonical Identifiers in LDAP

In LDAP, attributes like `cn`, `uid`, `mail`, or `displayName` appear in entries, search filters, and Spring LDAP code. However, **the attribute name seen in an application is not necessarily the underlying identifier of that attribute**. An LDAP schema defines each **attribute type** using an **Object Identifier (OID)**, optionally accompanied by one or more human-readable names (descriptors). UI users may also see yet another label, such as "Display Name", which does not necessarily match the schema name.

This lesson belongs to the **Attributes and Schema** chapter, focusing on distinguishing three layers of information:

1. **Canonical identifier of the attribute type:** the OID in the schema.
2. **Name and aliases of the attribute type:** the descriptors declared in the schema's `NAME` field.
3. **Display name:** either a **UI label** or the actual LDAP attribute named `displayName`. These two meanings are completely different.

Mastering these concepts helps you read schemas accurately, design stable data mappings, and use `LdapTemplate`, `LdapClient`, or ODM in Spring LDAP without confusing technical names with display labels.

## 1. Attribute Type Identifiers: OID and Descriptor

An LDAP schema defines attribute types. An attribute type has an **OID** as a hierarchical numeric string, such as:

```text
2.5.4.3
```

This OID identifies the standard **Common Name** attribute type, commonly referenced by the descriptor `cn`. Its schema definition can be represented roughly as follows (abbreviated):

```text
( 2.5.4.3 NAME 'cn' SUP name )
```

Where:

| Component | Meaning | Example |
| --- | --- | --- |
| `2.5.4.3` | OID identifying the attribute type | OID of `cn` |
| `NAME 'cn'` | Human-readable descriptor to reference the attribute type | `cn` |
| `SUP name` | Inherits from a parent attribute type in the schema | Attribute type `name` |
| `DESC '...'`, if present | Description intended for schema readers | A sentence explaining the attribute's meaning |

**The OID is the stable identifier of the attribute type**, while the descriptor is a convenient name for writing filters, retrieving attributes, and configuring applications. On a server, a descriptor must be defined and unambiguous across attribute types; two names point to the same OID only when the schema declares them as names of the same attribute type.

Some familiar identifiers:

| Attribute Type | Standard OID | Common Role |
| --- | --- | --- |
| `cn` | `2.5.4.3` | Common name |
| `sn` | `2.5.4.4` | Surname |
| `uid` | `0.9.2342.19200300.100.1.1` | User identifier |
| `mail` | `0.9.2342.19200300.100.1.3` | Email address |
| `displayName` | `2.16.840.1.113730.3.1.241` | Display name, when supported by schema |

This list shows identifiers in common standard schemas; **a server may not load or allow all of these attribute types**. When integrating with a real system, cross-check against the server's active schema and object classes.

## 2. What Is an Attribute Alias?

An attribute type can be declared with **multiple descriptors** within the same `NAME` clause:

```text
( 1.3.6.1.4.1.99999.1.17
  NAME ( 'personCode' 'staffCode' )
  DESC 'Demo: internal person identifier'
  EQUALITY caseIgnoreMatch
  SYNTAX 1.3.6.1.4.1.1466.115.121.1.15
  SINGLE-VALUE )
```

> This is a **hypothetical definition for learning**, including an illustrative OID. Do not use this OID in a real schema deployment. When creating custom attribute types for an organization, use an assigned or validly managed OID arc.

In this example, `personCode` and `staffCode` are **two names for the exact same attribute type**, not two separate fields. They share the same OID, syntax, matching rule, and `SINGLE-VALUE` constraint.

```text
             OID: 1.3.6.1.4.1.99999.1.17
                           │
               One attribute type
                  ┌────────┴────────┐
                  │                 │
          NAME personCode     NAME staffCode
          (descriptor)        (alias descriptor)
```

If the server loads this schema, the following conditions reference the same **attribute type**:

```ldap
(personCode=HR-042)
```

```ldap
(staffCode=HR-042)
```

Per the LDAP protocol, you can also reference the attribute type using its OID:

```ldap
(1.3.6.1.4.1.99999.1.17=HR-042)
```

All three expressions target the same attribute type if the server supports that schema. Value comparison rules are still governed by the **matching rule**.

Key points to remember:

- **Aliases do not create extra attributes or values.** With `SINGLE-VALUE` in the example, you cannot store one value under `personCode` and a different value under `staffCode` to bypass the single-value limit.
- **Aliases must be registered in the schema.** You cannot invent a new name in Spring LDAP code and expect the LDAP server to recognize it.
- **A descriptor is not necessarily the "full English name".** Names like `commonName` or `surname` are not automatically aliases just because they resemble English phrasing; check the server's `NAME` declaration.
- **Preferred names in docs and code should be consistent.** Pick one common descriptor verified in the schema. Which name a server returns in results can depend on the implementation and attribute selection parameters.
- **Do not confuse with LDAP alias entries.** The `alias` object class and `aliasedObjectName` attribute serve entry aliasing/name redirection; they are not "attribute aliases" declared via multiple descriptors in `NAME`.

## 3. "Display Name" Has Two Common Meanings

### 3.1. Display Name as a UI Label

In an account administration screen, an application might display:

| Label Seen by User | Technical Attribute Read by Application | Schema Identifier |
| --- | --- | --- |
| "Login ID" | `uid` | `0.9.2342.19200300.100.1.1` |
| "Last Name" | `sn` | `2.5.4.4` |
| "Work Email" | `mail` | `0.9.2342.19200300.100.1.3` |
| "Display Name" | `displayName` *or application rule* | Depends on data source |

Labels such as "Login ID" or "Work Email" are **UI labels**, chosen by the application for language and business presentation. Changing the label "Work Email" to "Corporate Email" **does not change** the `mail` attribute name, OID, or LDAP data.

In a schema definition, the `DESC` field is likewise a human-readable description; it **does not** create aliases or dictate mandatory default labels for every UI.

### 3.2. `displayName` as a Specific Attribute Type

LDAP also has a standard attribute type named **`displayName`** (OID `2.16.840.1.113730.3.1.241`). In schemas supporting `inetOrgPerson`, this attribute is commonly used for the name the user prefers to have displayed.

Example entry:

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
displayName: Lan N. (Engineering)
```

Here:

- `cn` and `displayName` are **two distinct attribute types**, each with its own OID and schema rules.
- `displayName: Lan N. (Engineering)` is a **real LDAP value**, distinct from an application labeling `cn` as "Display Name" in the UI.
- `uid=lan` in the DN identifies the entry under `ou=people`; editing `displayName` **does not automatically change the DN**.
- An application may choose to display `displayName` and fall back to `cn` if absent. That is an **application rule**, not automatic LDAP behavior.

Comparison table:

| Concept | Stored as an LDAP Attribute? | Has an Attribute Type OID? | Independently Changeable? |
| --- | --- | --- | --- |
| UI label "Display Name" | Not required | No | Yes, via UI configuration |
| `displayName` | Yes, if allowed by schema/object class | Yes | Modifiable subject to ACLs and schema |
| Alias descriptor `staffCode` | A name referencing an attribute type | Shares that type's OID | Schema changes can impact clients |
| DN `uid=lan,ou=people,...` | Identifies entry position | Not a single attribute type | Changed via appropriate rename/move operations |

## 4. `NAME`, `DESC`, `OID`, and `SINGLE-VALUE` Do Not Replace Each Other

When reading a schema definition, keep each role separate:

```text
( 1.3.6.1.4.1.99999.1.17
  NAME ( 'personCode' 'staffCode' )
  DESC 'Demo: internal person identifier'
  EQUALITY caseIgnoreMatch
  SYNTAX 1.3.6.1.4.1.1466.115.121.1.15
  SINGLE-VALUE )
```

| Element | What It Governs | What Not to Confuse It With |
| --- | --- | --- |
| OID | Identifies the attribute type | An attribute value of a specific person |
| `NAME` | One or more descriptors, including alternate names | A list of attribute values |
| `DESC` | Schema description for human readers | An alias or mandatory UI label |
| `SYNTAX` | Accepted data format | A field label |
| `EQUALITY` | Comparison rule for equality matching | A cardinality constraint |
| `SINGLE-VALUE` | Limits the attribute type to at most one value | Limits the number of descriptors in `NAME` |

**Object classes** are a separate constraint: whether an entry type can use this attribute type depends on the `MUST`/`MAY` lists of its effective object classes. Even with a valid descriptor and OID, adding the attribute can still be rejected if the entry's schema disallows it, permissions are missing, or syntax is violated.

**Attribute options are not aliases.** For instance, `cn;lang-vi` is an *attribute description* with a language option; `cn` remains the attribute type. Options are supported by the server according to its schema and implementation. Do not use the part after the semicolon as an arbitrary alternate name.

## 5. Inspecting Identifiers and Aliases on the LDAP Server

Do not guess aliases from documentation names, how an LDAP browser displays fields, or how an API returns keys. The reliable approach is **reading the subschema** published by the server, when permitted.

Common procedure:

1. Read the `subschemaSubentry` operational attribute from an entry (or the Root DSE if published by the server) to discover the applicable subschema DN.
2. Query that subschema entry and request the `attributeTypes` operational attribute.
3. Find the definition by OID or descriptor and read `NAME`, `DESC`, `SYNTAX`, `EQUALITY`, and `SINGLE-VALUE`.
4. Check the corresponding object classes to see whether the attribute is `MUST` or `MAY`, then test reading with an appropriately authorized bind account.

Illustrative `ldapsearch` example (adapt hostname, DN, and subschema DN to your environment):

```bash
# Query the Root DSE for the subschema location if published by the server.
ldapsearch -x -H ldaps://ldap.example.org:636 \
  -D "cn=readonly,ou=system,dc=example,dc=org" -W \
  -b "" -s base subschemaSubentry

# Read attribute type definitions on the returned subschema DN.
ldapsearch -x -H ldaps://ldap.example.org:636 \
  -D "cn=readonly,ou=system,dc=example,dc=org" -W \
  -b "cn=subschema" -s base attributeTypes
```

`cn=subschema` is only an **example value**: always use the actual DN returned by your server. `attributeTypes` can return a large number of definitions; some servers implement schema discovery differently, such as through dedicated schema trees and special permissions. When lacking schema read access, coordinate with the directory administrator rather than guessing names or OIDs.

In production environments, use LDAPS or StartTLS with certificate verification, and never pass passwords on the command line; `-W` prompts for the password interactively.

## 6. Using Verified Identifiers in Spring LDAP

Assume `ContextSource` already has base DN `dc=example,dc=org` and user entries reside under `ou=people`. A common practice is using **a stable descriptor supported by the server** in queries and mappings.

Java 17+ example with `LdapTemplate`:

```java
import java.util.Arrays;
import java.util.List;

import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

record DirectoryUser(String uid, List<String> commonNames, String displayName) {}

public class UserDirectory {
    private final LdapTemplate ldapTemplate;

    public UserDirectory(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<DirectoryUser> findByUid(String uid) {
        return ldapTemplate.search(
            query().base("ou=people")
                .attributes("uid", "cn", "displayName")
                .where("uid").is(uid),
            (ContextMapper<DirectoryUser>) context -> {
                DirContextOperations entry = (DirContextOperations) context;

                String[] cnValues = entry.getStringAttributes("cn");
                List<String> names = cnValues == null
                    ? List.of()
                    : Arrays.asList(cnValues);

                return new DirectoryUser(
                    entry.getStringAttribute("uid"),
                    names,
                    entry.getStringAttribute("displayName")
                );
            }
        );
    }
}
```

Explanation of each choice:

- `where("uid").is(uid)` builds a filter condition on the `uid` attribute. Use the query builder to handle input values safely rather than concatenating filter strings.
- `attributes("uid", "cn", "displayName")` requests the attributes needed by the application using descriptors verified in the schema.
- `getStringAttributes("cn")` preserves **all** values of `cn`; LDAP does not guarantee value ordering in a multi-valued attribute.
- `getStringAttribute("displayName")` reads the `displayName` attribute specifically; it **does not fall back** to `cn` automatically and does not turn into a UI label.
- If `displayName` is absent from the entry, the value may be `null`. The application should define fallback behavior and missing-data handling per business rules.

This example assumes the server's `inetOrgPerson` schema supports `displayName`, values are strings, and the bind account has read permissions. If the server does not support an attribute type, adjust your projection and mapping to match the real schema instead of inventing aliases in code.

### 6.1. Displaying a User's Name

A simple display rule at the application layer might look like:

```java
public static String labelFor(DirectoryUser user) {
    if (user.displayName() != null && !user.displayName().isBlank()) {
        return user.displayName();
    }
    if (!user.commonNames().isEmpty()) {
        // For example, pick the first value only if the application accepts this rule.
        return user.commonNames().get(0);
    }
    return user.uid();
}
```

**Note:** `cn` can have multiple values and has no priority order guaranteed by LDAP. If an authoritative name is required, enforce a dedicated data rule (such as always populating `displayName`), rather than treating the first element of `cn` as a "primary name" under the LDAP spec.

### 6.2. What Happens When Using Aliases in Queries?

In the hypothetical schema from Section 2, the server recognizes `personCode` and `staffCode` as two descriptors for the same type. The query:

```java
ldapTemplate.search(
    query().base("ou=people").where("staffCode").is("HR-042"),
    (ContextMapper<String>) context ->
        ((DirContextOperations) context).getStringAttribute("uid")
);
```

references the same attribute at the schema level as a filter written with `personCode`. However, **do not assume** the keys in the returned result object will always come back from the server/JNDI under the exact alias you supplied. Some servers return a different descriptor or OID; client libraries may also handle alternate names differently. For stable systems, standardize on one canonical descriptor at the query/mapping boundary and test against the actual LDAP server.

### 6.3. When to Use an OID Instead of a Name

OIDs are useful when reading schemas, comparing definitions across servers, and checking whether two descriptors refer to the same attribute type. LDAP allows using an OID as the attribute type identifier in filters when the type is recognized by the server.

However, **an OID does not bypass schema constraints or access controls**. If a client sends an OID not defined on the server, the operation will still fail. For common attributes in Spring LDAP, using verified descriptors is usually easier to read and maintain; for custom attributes, maintain clear descriptor ↔ OID mapping documentation and test compatibility whenever the schema changes.

## 7. Application Design and Safe Schema Changes

Suppose a system initially uses `personCode`, and operations later want to refer to it as `staffCode`. If both descriptors are declared for the same OID, two systems can reference the same attribute type. Still, several conditions apply:

| Change | Does It Change the Attribute Type? | What to Check |
| --- | --- | --- |
| Changing UI label "Staff ID" → "Employee ID" | No | UI, copy, and localization |
| Using another alias descriptor already in the schema | No | Whether the server registers the alias and the client supports it |
| Adding an alias descriptor to `NAME` in the existing schema | Does not change OID, but **changes the schema** | Admin approval, rollout capability, older clients |
| Changing an entry's `displayName` | Does not change OID or DN via this operation | ACLs, syntax, data, and display rules |
| Creating a new attribute type with a different OID | Yes | Schema, object classes, data, migration, and queries |
| Removing an old alias from the schema | Does not alter stored data by itself, but can break clients | Audit every filter, mapping, and integration using the old name |

A maintainable code structure centralizes LDAP names in the directory access layer instead of scattering literals like `"displayName"`, `"uid"`, and custom descriptors throughout the application. Clearly distinguish at that layer which names are **LDAP attributes**, which are **DTO fields**, and which are **display labels**.

When updating schemas on a directory server, review the impact on existing entries, matching rules, object classes, binary data, ACLs, and downstream consumers before deployment. Adding an alias does not replace proper schema governance.

## 8. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| The "long English name" of an attribute is always a valid alias | Only descriptors listed in the schema's `NAME` clause are defined names |
| `NAME ( 'personCode' 'staffCode' )` creates two data columns | Those are two names for **one** attribute type |
| `DESC` is the mandatory display name in the UI | `DESC` only documents the schema; the UI defines its own labels |
| `displayName` is just a label for `cn` | `displayName` is an independent attribute type with its own OID |
| Editing `displayName` changes the user's DN | The DN is determined by the RDN/entry path; renaming an entry requires a proper rename operation |
| Using an OID always fixes "unknown attribute" errors | The server must still recognize that OID in its schema |
| Aliases let you bypass `SINGLE-VALUE` | Cardinality constraints apply to the **attribute type**, regardless of which descriptor is used |
| Spring LDAP automatically treats DTO field names as schema aliases | Java mappings and LDAP schemas are separate naming systems and must be explicitly configured |

## 9. Self-Check Practice Exercise

Given the hypothetical schema definition:

```text
( 1.3.6.1.4.1.99999.1.17
  NAME ( 'personCode' 'staffCode' )
  DESC 'Demo: internal person identifier'
  EQUALITY caseIgnoreMatch
  SYNTAX 1.3.6.1.4.1.1466.115.121.1.15
  SINGLE-VALUE )
```

And the hypothetical entry:

```ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Lan Nguyen
sn: Nguyen
displayName: Lan N. (Engineering)
personCode: HR-042
```

*Assume the entry's object class has been validly extended to allow `personCode`, and this schema is loaded on the server.*

1. What is the canonical identifier of `personCode`? Is `staffCode` a different attribute type?
2. Can searching by `(staffCode=HR-042)` match the entry?
3. Can you add `staffCode: HR-999` as a "second field" alongside `personCode: HR-042`?
4. If the UI changes the label "Mã nhân viên" to "Employee code", does the LDAP definition need to be edited?
5. If the application changes `displayName` to `Lan Nguyen`, does the entry's DN change automatically?
6. Why should you read the `attributeTypes` attribute of the subschema instead of assuming `commonName` is always an alias for `cn`?

**Answers and Explanations:**

1. OID `1.3.6.1.4.1.99999.1.17` in this **learning example**. `staffCode` is an alias descriptor sharing the same OID as `personCode`.
2. Yes, when the server supports the hypothetical schema, the entry permits this attribute type, and query permissions are sufficient.
3. Not as two independent fields: both descriptors refer to a single attribute type with `SINGLE-VALUE`; adding another value violates the constraint.
4. No. That is a UI label change, not an attribute type change.
5. No. Modifying `displayName` does not change the RDN/entry path.
6. Aliases must be verified in the `NAME` list active on the server; a familiar phrasing in documentation does not guarantee the server registers it.

## 10. Summary and References

In LDAP, an **OID** identifies an attribute type; descriptors in `NAME` are names recognized by the schema, which may include multiple aliases. A **UI label** is how an application presents data and plays no role in schema identification. Separately, **`displayName`** is the name of an actual attribute type, independent of `cn` and independent of UI "Display Name" labels.

When working with Spring LDAP, verify the server's schema, standardize descriptors across queries and mappings, handle optional and multi-valued attributes properly, and distinguish between **changing a UI label**, **changing a schema descriptor**, and **changing an attribute value**. These distinctions help prevent search, mapping, and schema deployment issues in real LDAP systems.

Further reading:

- [RFC 4512 — LDAP: Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512): attribute types, OIDs, descriptors, subschema, and schema definitions.
- [RFC 4519 — LDAP: Schema for User Applications](https://www.rfc-editor.org/rfc/rfc4519): standard attributes such as `cn`, `sn`, and `uid`.
- [RFC 2798 — Definition of the inetOrgPerson LDAP Object Class](https://www.rfc-editor.org/rfc/rfc2798): definitions of `displayName` and `inetOrgPerson`.
- [Spring LDAP Reference Documentation](https://docs.spring.io/spring-ldap/reference/): using `ContextSource`, `LdapTemplate`, query APIs, and attribute mapping.
