# Required Attributes by Object Class in LDAP

When adding a user or group with Spring LDAP, you cannot send an arbitrary set of attributes to an LDAP server. The **schema** specifies which *object classes* an entry belongs to, which attributes must be present, and which attributes are allowed to appear. Understanding **`MUST`** and **`MAY`** is essential for creating, modifying, and mapping entries with `LdapTemplate`, `LdapClient`, or ODM without running into schema errors.

This lesson belongs to the **Attributes and Schema** section of SPRING_LDAP. The examples use the familiar `person`, `inetOrgPerson`, `organizationalUnit`, and `groupOfNames` classes; specific LDAP servers may add their own classes, attributes, DIT rules, and constraints.

## 1. What Is an Object Class?

Each LDAP entry has a **DN** (its position in the Directory Information Tree – DIT), a set of attributes, and the special `objectClass` attribute listing the classes to which the entry belongs.

User example:

~~~ldif
dn: uid=an,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an
cn: Nguyen Van An
sn: Nguyen
mail: an@example.org
~~~

| Component | Role |
| --- | --- |
| `dn` | Identifies the entry's position; the leftmost component `uid=an` is the RDN |
| `objectClass` | Set of classes declared by the entry |
| `uid` | Identifying attribute in this example, also serving as the RDN attribute |
| `cn` | Common name, the user's common/full name |
| `sn` | Surname, family name per the schema |
| `mail` | Email, typically an optional attribute |

An object class is defined in the schema with elements such as:

- **OID/NAME**: identifier and name of the class.
- **SUP**: parent class (superclass) from which definitions are inherited.
- **ABSTRACT**, **STRUCTURAL**, **AUXILIARY**: class kind classification.
- **MUST**: required *attribute types*.
- **MAY**: allowed but optional *attribute types*.

In the LDAP standard, the schema is a contract enforced by the **server**. Java DTOs or annotations do not alter that contract on their own.

## 2. Exact Meaning of `MUST` and `MAY`

Simplified definition of the `person` class:

~~~text
NAME: person
SUP: top
KIND: STRUCTURAL
MUST: cn, sn
MAY: userPassword, telephoneNumber, seeAlso, description
~~~

This is a conceptual presentation, not a complete schema definition string. On the server, schema syntax uses object class expressions and OIDs.

| Concept | Condition on an Entry | Example |
| --- | --- | --- |
| **MUST** | Attribute must exist with at least one valid value | `person` requires `cn` and `sn` |
| **MAY** | Attribute may be present or absent | `person` may have `telephoneNumber` |
| Not allowed by class/schema | Usually cannot be sent in the entry | An undeclared custom attribute |
| `SINGLE-VALUE` | Attribute can have at most one value | Depends on the attribute type definition |
| Multi-valued attribute | Can have multiple values if the schema allows | `objectClass`, `member` |

**`MUST` does not mandate a fixed value.** `person` must have `cn`, which could be "Nguyen Van An" or another name, as long as the value satisfies the syntax and server constraints. **`MAY` does not mean any value is valid**; optional attributes are still subject to data type, cardinality, and policy checks.

You must also distinguish **allowed by schema** from **access permissions**. `mail` might be permitted in the schema yet absent from the entry, or the current account might not be permitted to read/modify it. A query not returning an attribute is not enough to conclude that the attribute is absent.

## 3. How `MUST` Is Inherited

An object class inherits requirements from its parent class via `SUP`. A familiar class chain:

~~~mermaid
flowchart TD
  T["top · ABSTRACT<br/>MUST: objectClass"]
  P["person · STRUCTURAL<br/>Additional MUST: cn, sn"]
  O["organizationalPerson · STRUCTURAL<br/>No additional MUST"]
  I["inetOrgPerson · STRUCTURAL<br/>No additional MUST"]
  T --> P --> O --> I
~~~

This means:

1. `top` requires `objectClass`.
2. `person` inherits `top` and adds `cn` and `sn`.
3. `organizationalPerson` inherits `person` and adds several optional attributes.
4. `inetOrgPerson` inherits `organizationalPerson`, typically allowing additional attributes like `uid`, `mail`, and `givenName`, while **not removing any parent MUSTs**.

Therefore, a standard `inetOrgPerson` entry must have at least `objectClass`, `cn`, and `sn`; `mail` is not needed to satisfy that standard MUST set.

Way to think about combining requirements:

~~~text
Effective MUST of entry =
  MUST from current class
  + MUST inherited from superclasses
  + MUST from applied auxiliary classes
  + additional schema/DIT constraints if any
~~~

Addition here illustrates **merging constraint sets**, not the full schema-validation algorithm of an LDAP server.

### Why Does the Example Still Need `uid` If `uid` Is `MAY`?

In standard `inetOrgPerson`, `uid` is optional. However, the example DN is:

~~~text
uid=an,ou=people,dc=example,dc=org
~~~

The RDN `uid=an` requires the entry to contain the matching `uid: an` value per naming rules. This is a **naming/RDN constraint**, not a `MUST` declared by `inetOrgPerson`.

Comparison:

- **From object class:** `cn` and `sn` are required regardless of which RDN the DN uses.
- **From naming:** `uid` must be present with the matching value when the DN uses `uid=an`.
- **From business rules:** an organization may require an email address, even if the schema places `mail` under `MAY`.

Do not assume an attribute is `MUST` just because it appears in the DN; equally, do not remove an attribute referenced by the DN just because it is `MAY`.

## 4. Examples of Commonly Used LDAP Classes

| Object Class | Kind | Typical Effective MUST | Commonly Optional Attributes |
| --- | --- | --- | --- |
| `organizationalUnit` | STRUCTURAL | `objectClass`, `ou` | `description`, `telephoneNumber` |
| `inetOrgPerson` | STRUCTURAL | `objectClass`, `cn`, `sn` | `uid`, `mail`, `givenName` |
| `groupOfNames` | STRUCTURAL | `objectClass`, `cn`, `member` | `description`, `owner` |

This table highlights key constraints from standard classes, not an exhaustive list of every permitted attribute on every server.

### A. Organizational Unit

~~~ldif
dn: ou=engineering,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: engineering
description: Engineering department
~~~

`ou` is a MUST of `organizationalUnit`. Removing `ou` from this entry both drops a required attribute and leaves no value matching the `ou=engineering` RDN.

### B. Person

~~~ldif
dn: uid=an,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an
cn: Nguyen Van An
sn: Nguyen
~~~

It has no `mail`, yet still satisfies all MUSTs. If you omit `sn: Nguyen`, creating the entry usually fails because `person` requires `sn` even though `inetOrgPerson` does not redeclare it.

### C. Group

~~~ldif
dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: developers
member: uid=an,ou=people,dc=example,dc=org
~~~

Standard `groupOfNames` requires **`cn` and `member`**. A group without any `member` value does not satisfy this class's MUST. If you need empty groups, choose a class or approach **supported by the server**; do not add a dummy member to bypass the constraint.

A `member` value has DN syntax, though whether the server checks that the referenced target exists can depend on server configuration; do not equate valid DN syntax with entry existence checks.

## 5. Auxiliary Classes Can Add More MUSTs

In addition to a **structural class** describing the main entry type, LDAP has **auxiliary classes** to attach extra attributes. A *hypothetical* illustration:

~~~text
STRUCTURAL: inetOrgPerson
  Effective MUST: objectClass, cn, sn

AUXILIARY: customSecurityProfile
  Additional MUST: securityLevel

When both classes apply:
  MUST: objectClass, cn, sn, securityLevel
~~~

`customSecurityProfile` and `securityLevel` are only hypothetical names and are **not defined in standard schemas**. Do not send them to a real server without creating/verifying the schema first.

Regarding class structure:

- An entry typically uses a single **valid structural class chain**, such as `person` → `organizationalPerson` → `inetOrgPerson`.
- You cannot arbitrarily combine two independent structural classes, such as `inetOrgPerson` and `groupOfNames`, on the same entry.
- An auxiliary class can add both `MUST` and `MAY` attributes. Whether it may be used on a particular entry type can also depend on DIT content rules and server policies.
- When removing an auxiliary class, check which attributes were only permitted by that class; removing the class does not automatically delete every associated attribute.

**Practical conclusion:** inspect the entire `objectClass` set and its inheritance chain, not just the last class name or the immediate structural class.

## 6. How Do Object Class and Attribute Type Differ?

An object class determines **which attributes must/may be present**. An *attribute type* defines the **nature of an attribute**.

| Schema Element | Controls | Example Meaning |
| --- | --- | --- |
| Object class `MUST`/`MAY` | Required vs. allowed attributes | `person` requires `sn` |
| Attribute `SYNTAX` | Data type | String, number, DN, binary… |
| Attribute `SINGLE-VALUE` | Maximum number of values | One value if declared single-valued |
| Attribute `EQUALITY`/`SUBSTR`/`ORDERING` | Comparison/search rules | String, numeric, ordering comparison |
| Attribute `USAGE`, `NO-USER-MODIFICATION` | Operational attribute characteristics | Server-managed attributes |

An entry that **satisfies every MUST can still be rejected** for invalid value syntax, assigning multiple values to a single-valued attribute, containing disallowed attributes, invalid DN/RDN, or insufficient write permissions.

For instance, `mail` may be `MAY` according to the object class yet still must conform to the server's enforced syntax. Conversely, `member` is a MUST of `groupOfNames` with DN value syntax; passing a string that cannot be parsed as a DN can trigger a syntax error.

## 7. How Spring LDAP Handles These Constraints

~~~mermaid
flowchart TD
  A["Service creates Java entry"] --> B["Business validation"]
  B --> C["LdapTemplate / LdapClient / ODM"]
  C --> D["ContextSource: URL, base DN, bind"]
  D --> E["LDAP server"]
  E --> F{"Schema, naming, ACL valid?"}
  F -->|Yes| G["Write entry"]
  F -->|No| H["LDAP error"]
~~~

Each layer has distinct responsibilities:

- **`ContextSource`** provides connections and bind credentials; it does not populate `MUST` attributes for entries.
- **`LdapTemplate`/`LdapClient`** executes LDAP operations; create, modify, and search operations go through the server.
- **ODM or mappers** convert entries into Java data; Java annotations or nullable fields do not alter the schema.
- **The LDAP server** is the final authority validating schema, naming, ACLs, and additional policies.

### Adding an Entry with `LdapTemplate`

Assuming `LdapContextSource` has base `dc=example,dc=org`, the DN constructed below will be **relative to the configured base**:

~~~java
import javax.naming.Name;
import org.springframework.ldap.core.DirContextAdapter;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public class PersonDirectory {
    private final LdapTemplate ldapTemplate;

    public PersonDirectory(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void createPerson(
            String uid, String commonName, String surname, String email) {

        if (uid == null || uid.isBlank()
                || commonName == null || commonName.isBlank()
                || surname == null || surname.isBlank()) {
            throw new IllegalArgumentException("Missing required person fields");
        }

        Name dn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();

        DirContextAdapter entry = new DirContextAdapter(dn);
        entry.setAttributeValues("objectClass", new String[]{
                "top", "person", "organizationalPerson", "inetOrgPerson"
        });
        entry.setAttributeValue("uid", uid);
        entry.setAttributeValue("cn", commonName);
        entry.setAttributeValue("sn", surname);

        if (email != null && !email.isBlank()) {
            entry.setAttributeValue("mail", email);
        }

        ldapTemplate.bind(entry);
    }
}
~~~

Explanation of each choice:

1. `LdapNameBuilder` builds the DN and escapes RDN values properly, avoiding raw string concatenation from `uid`.
2. `objectClass` specifies a class hierarchy compatible with `inetOrgPerson`.
3. `cn` and `sn` are included because `person` requires them.
4. `uid` is included to match the `uid=...` RDN.
5. `mail` is only written when non-empty because it is optional in the example schema.
6. `ldapTemplate.bind(entry)` also requires that the entry does not already exist, the parent `ou=people` already exists, and the bind account has write permissions. Satisfying MUSTs alone does not guarantee the operation succeeds.

This code only illustrates schema concepts: in a real system, add UID and email validation rules, error handling, least-privilege permissions, timeouts, certificate-verified LDAPS/StartTLS connections, and credential protection.

### Modifying an Entry Can Leave a MUST Missing

Suppose an entry currently has:

~~~text
cn: Nguyen Van An
sn: Nguyen
mail: an@example.org
~~~

If you call `modifyAttributes(...)` and **completely remove `sn`**, the remaining entry no longer satisfies `person`'s MUST; the server will typically reject it. **Changing `sn` to another valid value** is a different operation.

When writing or synchronizing multiple fields, distinguish `null`, empty strings, and *remove attribute* instructions according to the API in use. Do not replace the entire set of attributes just to update an email if doing so could drop existing MUST attributes.

### ODM and Differences Between Java Fields and LDAP Attributes

~~~java
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(base = "ou=people",
       objectClasses = {"top", "person",
                        "organizationalPerson", "inetOrgPerson"})
public class DirectoryPerson {
    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "sn")
    private String surname;

    @Attribute(name = "mail")
    private String email;

    public DirectoryPerson() {}
    // Getters/setters as needed.
}
~~~

`@Entry` and `@Attribute` declare how mapping works. The `surname` field can be set to `null` in Java, yet the LDAP server still requires `sn` if the entry belongs to `person`. ODM does not automatically ensure every created object conforms to the schema. Application-level validation is needed for early feedback, along with handling actual server errors, especially when the schema or mappings evolve.

## 8. Reading the Actual Schema on the Server

Not every directory uses the exact same class set. Active Directory, OpenLDAP, and other LDAP systems can differ in extended schemas, naming rules, attribute types, and policies.

To inspect:

1. Read the `subschemaSubentry` operational attribute from an appropriate entry in the data subtree.
2. From the returned subschema subentry DN, read the `objectClasses` and `attributeTypes` attributes if authorized.
3. Locate the class definition in use, follow `SUP` up to parent classes, and combine all `MUST` attributes.
4. Check auxiliary classes, DIT content rules, syntax, cardinality, and ACLs.
5. Test creates/updates in an isolated environment. Do not infer the server's schema from a class name or Java entity.

Example read using a tool supporting `ldapsearch`:

~~~bash
# Find the DN of the published subschema subentry.
ldapsearch -LLL -x \
  -H ldaps://ldap.example.org:636 \
  -D "cn=directory-reader,ou=service,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s base \
  "(objectClass=*)" subschemaSubentry

# Replace <SCHEMA_DN> with the returned value.
ldapsearch -LLL -x \
  -H ldaps://ldap.example.org:636 \
  -D "cn=directory-reader,ou=service,dc=example,dc=org" -W \
  -b "<SCHEMA_DN>" -s base \
  "(objectClass=*)" objectClasses attributeTypes
~~~

`-W` prompts for the password interactively, avoiding placing real passwords in shell history. The DN, URL, and account in this example are hypothetical. Permissions to read subschema or how a server publishes its schema can vary.

## 9. Common Errors When Attributes Are Missing or Invalid

| Situation | Common LDAP Result Code | Where to Investigate |
| --- | --- | --- |
| `inetOrgPerson` missing `sn` | `objectClassViolation (65)` | Check `MUST` of `person` and parent chain |
| Attribute unknown to schema | `undefinedAttributeType (17)` | Check attribute name and type declaration |
| Value fails syntax check | `invalidAttributeSyntax (21)` | Check syntax and accepted value format |
| Value violates limit or single-value rule | Possibly `constraintViolation (19)` | Check attribute type and policies |
| Attribute outside allowed set | Usually `objectClassViolation (65)` | Check `MAY`, auxiliary classes, and extended schema |
| All MUSTs present, but write fails | `insufficientAccessRights (50)` | Check ACLs and bind identity |
| Parent entry does not exist | `noSuchObject (32)` | Check DN, base, and DIT tree |
| DN already exists | `entryAlreadyExists (68)` | Check for duplicate identifier |

An error may involve multiple invalid conditions; the server typically reports whichever violation it detects first. For example, omitting the RDN attribute might return a naming error instead of a missing-MUST message. Therefore, **do not equate every `bind` error with a schema violation**.

Spring LDAP translates LDAP/JNDI errors into library exceptions. When logging for investigation, record the operation type, error code, and relevant context without exposing bind passwords or unrelated personal data.

## 10. Practice Lab and Answers

Set up a test directory containing `ou=people` and `ou=groups` OUs and an account with scoped write access there. Create entries with these variations:

| Case | Class | Attributes | Expected Result (MUST Check Only) |
| --- | --- | --- | --- |
| A | `inetOrgPerson` with parent classes | `objectClass`, `uid`, `cn`, `sn` | Pass |
| B | `inetOrgPerson` | Same as A, but **missing `sn`** | Fail |
| C | `inetOrgPerson` | Same as A, but **without `mail`** | Pass |
| D | `organizationalUnit` | `objectClass`, `ou` | Pass |
| E | `organizationalUnit` | Missing `ou` | Fail |
| F | `groupOfNames` | `objectClass`, `cn`, missing `member` | Fail |
| G | `groupOfNames` | `objectClass`, `cn`, one valid `member` DN | Pass |

Every case must still have a valid DN, parent, naming rules, schema, and ACLs. "Passing MUST" is a **necessary condition**; it does not automatically guarantee write success on every server.

**Answer on your own:**

1. Why must `inetOrgPerson` have `sn` if its own class definition does not directly list `MUST sn`?
2. Is an `inetOrgPerson` entry missing `mail` always schema-invalid?
3. `uid` is MAY, yet the DN is `uid=an,...`: can `uid` be completely omitted?
4. Does an auxiliary class adding a new MUST remove the MUSTs inherited from `person`?
5. Why can Java validate required fields yet still have the server reject the entry?
6. Once all MUSTs are satisfied, what other constraints still need checking?

**Answers:**

1. Because `inetOrgPerson` inherits `organizationalPerson` → `person`; `person` requires `cn` and `sn`.
2. No; `mail` is usually MAY. Organizational policies may separately require an email.
3. Not for the illustrated RDN; `uid: an` must be present per naming rules.
4. No; requirements are merged, not replaced.
5. Because the server schema may be extended, and the server also validates DNs, syntax, access permissions, and content rules.
6. Attribute syntax, cardinality, allowed attribute set, valid structural class, RDN/parent, ACLs, and server constraints.

## 11. Key Takeaways

- **`MUST`** specifies required attributes; **`MAY`** permits optional attributes. Always inspect **inheritance from parent classes** and auxiliary classes.
- Typical `inetOrgPerson` requires `cn` and `sn` due to inheriting `person`. `uid` may be required by the RDN even though it is MAY.
- Satisfying MUST does not replace checks for syntax, cardinality, naming, permissions, or business rules.
- With `ContextSource`, `LdapTemplate`/`LdapClient`, and ODM, prepare schema-compliant data, use TLS connections and least-privilege accounts, and test writes against an isolated directory.
- When servers differ, retrieve definitions from the **schema published by the target LDAP server** and verify through controlled testing.
