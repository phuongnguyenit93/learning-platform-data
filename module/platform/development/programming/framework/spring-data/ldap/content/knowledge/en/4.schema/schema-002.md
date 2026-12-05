# Structural, Auxiliary, and Abstract Object Classes

## Lesson Objectives

In LDAP, an **entry** is not an arbitrary set of attributes. Every entry must conform to the directory's **schema**: which types of objects are allowed to exist, which attributes are required, which attributes are optional, and how object classes relate to one another. **Object classes** are the key mechanism for describing those rules.

In the **SPRING_DATA_LDAP** module, Spring Data LDAP helps map hierarchical entries to Java objects and query them via repositories or **LdapTemplate**. However, no matter how valid a Java class is, it does not replace the LDAP server's schema validation. When creating or updating an entry, the server still decides whether the combination of **objectClass** and attributes is valid.

After this lesson, you will be able to:

- Distinguish the three kinds of object classes: **ABSTRACT**, **STRUCTURAL**, and **AUXILIARY**.
- Read object class inheritance diagrams and understand the **single structural class chain** rule for each entry.
- Distinguish required **MUST** attributes from allowed **MAY** attributes, including inherited attributes.
- Design valid LDAP entries and explain typical schema errors.
- Map object classes to Java using Spring Data LDAP, create entries via LdapTemplate, and test against a directory with a real schema.

## 1. What Is an Object Class?

LDAP organizes data into a tree of entries, each with a **distinguished name (DN)** identifying its location. For example, an employee has the DN:

```text
uid=an,ou=people,dc=example,dc=org
```

**objectClass** is a multivalued LDAP attribute. Its values indicate which object classes an entry belongs to. The schema describes each class by its name/OID, parent class, class kind, and **MUST** and **MAY** attribute sets.

A typical entry following the **inetOrgPerson** schema:

```ldif
dn: uid=an,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an
cn: An Tran
sn: Tran
mail: an@example.org
```

Here:

- **dn** identifies and places the entry under the **ou=people** branch.
- **objectClass** declares the entry's classes.
- **cn** (common name), **sn** (surname), **uid**, and **mail** are data attributes permitted by the schema of the declared classes.
- **top**, **person**, **organizationalPerson**, and **inetOrgPerson** appear together, but they are **not** four independent structures; these classes form a single valid inheritance chain.

Do not confuse **objectClass** with a Java class name. For example, a Java class `Employee` can map to the LDAP object class `inetOrgPerson`; naming it `Employee` does not automatically create an `employee` definition in the LDAP schema.

### Components of an Object Class Definition

A schema declaration has the following conceptual form (with some details omitted):

```text
objectClasses: (
  2.5.6.6
  NAME 'person'
  SUP top
  STRUCTURAL
  MUST ( sn $ cn )
  MAY ( userPassword $ telephoneNumber $ seeAlso $ description )
)
```

| Component | Meaning |
| --- | --- |
| **OID** (`2.5.6.6`) | Unique identifier of the class definition in the schema |
| **NAME** (`person`) | Human-readable name of the object class |
| **SUP** (`top`) | Superior (parent) class from which rules/attributes are inherited |
| **ABSTRACT / STRUCTURAL / AUXILIARY** | Classification of the object class |
| **MUST** | Attributes required for an entry to satisfy that class |
| **MAY** | Attributes allowed to be present, though not required |

A class can inherit required and optional attributes from its parent classes. The schema also defines **attribute types** specifying syntax, matching rules, value cardinality, and other constraints: putting an attribute in `MAY` does not mean any arbitrary string is a valid value.

## 2. Three Kinds of Object Classes

| Kind | Role | Can serve as an entry's primary structural class? | Example |
| --- | --- | --- | --- |
| **ABSTRACT** | Provides a base class and common rules for subclasses | **No**; abstract classes alone are insufficient to create a normal entry | `top` |
| **STRUCTURAL** | Defines the core entry type; structural classes in an entry must share one inheritance chain | **Yes** | `person`, `organizationalPerson`, `inetOrgPerson`, `organizationalUnit` |
| **AUXILIARY** | Adds a set of attributes/capabilities to an entry that already has a structural class | **No**; must accompany a structural class | `posixAccount` when the directory has the RFC 2307 schema |

### 2.1. ABSTRACT: Foundation for Inheritance

**ABSTRACT** describes common characteristics that other classes inherit from. The most prominent abstract class is **`top`**, the ancestor of many classes in LDAP schemas.

**`top` does not represent a specific kind of person, group, or organizational unit.** An entry declaring only `objectClass: top` without an appropriate structural class will not satisfy standard schema requirements.

Key points:

- Abstract classes are not instantiated on their own as concrete entry types.
- ABSTRACT can serve as the parent of other class kinds; inheritance semantics are defined by **SUP**.
- `top` usually appears in the `objectClass` list of actual entries, but the class defining the core entry type is still a **STRUCTURAL** class.

### 2.2. STRUCTURAL: Defining the Nature of an Entry

**STRUCTURAL** indicates whether an entry is a person, organizational unit, group, or another LDAP structure. Structural classes can inherit from one another:

```mermaid
flowchart TD
    A["top (ABSTRACT)"] --> B["person (STRUCTURAL)"]
    B --> C["organizationalPerson (STRUCTURAL)"]
    C --> D["inetOrgPerson (STRUCTURAL)"]
    D -. "Adds attributes from auxiliary class" .-> E["posixAccount (AUXILIARY)"]
```

For example:

- `person` is STRUCTURAL, inheriting from `top`.
- `organizationalPerson` is STRUCTURAL, inheriting from `person`.
- `inetOrgPerson` is STRUCTURAL, inheriting from `organizationalPerson`.

An entry can list all three STRUCTURAL classes above because **they lie on the same inheritance chain**. In the employee An example, the most specific structural class is **`inetOrgPerson`**.

**Core rule:** an entry must have **a single valid STRUCTURAL inheritance chain**. This differs from the imprecise statement “each entry can only have one STRUCTURAL `objectClass` value.”

An **invalid** example is an entry simultaneously declaring `person` and `organizationalUnit` if those two classes belong to two STRUCTURAL branches with no parent–child relationship. They represent two different core entry types.

Many servers also maintain an operational attribute **`structuralObjectClass`** to store the most specific structural class. That attribute is typically computed and protected by the server and should not be written directly as a business attribute.

### 2.3. AUXILIARY: Adding Attributes/Capabilities

**AUXILIARY** extends the capabilities of an entry that already has a STRUCTURAL class. For example, an employee account uses `inetOrgPerson` to store contact data while also using **`posixAccount`** to store POSIX/Unix-style account details.

```ldif
dn: uid=an,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
objectClass: posixAccount
uid: an
cn: An Tran
sn: Tran
mail: an@example.org
uidNumber: 12001
gidNumber: 10001
homeDirectory: /home/an
```

In this example:

- **`inetOrgPerson`** remains the most specific STRUCTURAL class.
- **`posixAccount`** is an AUXILIARY class (under the widely used RFC 2307 schema) providing extra attributes required for a POSIX account.
- **`cn`**, **`uid`**, **`uidNumber`**, **`gidNumber`**, and **`homeDirectory`** are required attributes of `posixAccount` under that definition; some attributes may simultaneously be permitted by other classes.

This example only works if the directory **has loaded/allows the schema containing `posixAccount`**. Some directories have different schemas or **DIT content rule** policies restricting which AUXILIARY classes may be attached to which STRUCTURAL classes. Being AUXILIARY does not mean `posixAccount` can be attached to every entry on every server.

**AUXILIARY does not replace STRUCTURAL.** If an entry only declares `top` and `posixAccount`, it lacks an actual structural class and is not a valid account model in this example.

## 3. Reading Inheritance and MUST/MAY Rules

When deciding whether an entry is valid, start from the **most specific STRUCTURAL class**, walk up through parent classes, and then include all **AUXILIARY classes**.

| Class | Kind | Inherits from | Typical meaning |
| --- | --- | --- | --- |
| `top` | ABSTRACT | No parent class | Root of the object class chain |
| `person` | STRUCTURAL | `top` | Requires `cn` and `sn` |
| `organizationalPerson` | STRUCTURAL | `person` | Extends person info in an organization |
| `inetOrgPerson` | STRUCTURAL | `organizationalPerson` | Adds Internet profile capabilities, e.g., `uid`, `mail` |
| `posixAccount` | AUXILIARY | `top` | Adds POSIX account info such as `uidNumber`, `gidNumber`, `homeDirectory` |

For an `inetOrgPerson` entry:

1. It inherits from `organizationalPerson` and `person`, so **`cn` and `sn` remain required**.
2. Attributes such as `mail` or `uid` can be used when permitted by the corresponding schema, but **that does not make them MUST attributes of `inetOrgPerson`**.
3. If `posixAccount` is added, the MUST set expands. For example, **`uidNumber`**, **`gidNumber`**, and **`homeDirectory`** become required even though they were not needed with `inetOrgPerson` alone.
4. Rules regarding value syntax, uniqueness if configured, RDN, DIT content rules, and ACLs can still restrict operations.

**MUST** means an entry with that class must possess the attribute per schema rules. **MAY** means the schema permits the attribute, not that the user has permission to modify it. **ACL** is a separate access-control layer independent of object class definitions.

Some LDAP servers enforce additional policies, such as naming constraints, uniqueness overlays, or matching rules; do not infer such policies from `MUST/MAY` alone.

### 3.1. Three Entries for Comparison

<details>
<summary>Entry A — valid under the basic user schema</summary>

```ldif
dn: uid=an,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an
cn: An Tran
sn: Tran
```

Valid STRUCTURAL chain; `cn` and `sn` are present. `mail` is optional.
</details>

<details>
<summary>Entry B — invalid because a required attribute is missing</summary>

```ldif
dn: cn=An Tran,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
cn: An Tran
```

The entry has `person` but is missing **`sn`**; the directory typically returns an object class violation error.
</details>

<details>
<summary>Entry C — invalid because two structural classes are from different branches</summary>

```ldif
dn: cn=An Tran,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalUnit
cn: An Tran
sn: Tran
ou: people
```

`person` and `organizationalUnit` are both STRUCTURAL but do not belong to the same inheritance chain. Providing `cn`, `sn`, and `ou` does not make this class combination valid.
</details>

> **Note:** These examples assume the `ou=people,dc=example,dc=org` branch exists, the server has the corresponding standard schema, and the operating account has sufficient permissions. If the parent branch does not exist yet, you may encounter `noSuchObject` before schema checks are even reached.

## 4. DN Naming, objectClass, and Attribute Type Rules

To read an entry accurately, distinguish three groups of information:

| Component | Example | Answers the question |
| --- | --- | --- |
| **DN / RDN** | `uid=an,ou=people,dc=example,dc=org` | Where does the entry live and what is its name? |
| **objectClass** | `inetOrgPerson`, `posixAccount` | What type is the entry, and what attributes are required/allowed? |
| **attribute type** | `uid`, `cn`, `sn`, `mail`, `uidNumber` | What syntax, matching rules, and value cardinality does the attribute have? |

A DN placed in the `ou=people` branch **does not automatically turn the entry into a `person`**. Likewise, having a `mail` field in Java code does not guarantee the server accepts `mail`: a declared class or related schema rule must allow that attribute.

An RDN such as `uid=an` must also align with the entry's attributes and the directory's naming rules. Depending on the schema, object class, and server configuration, the RDN or parent may be constrained by **name forms** and **DIT structure rules**.

## 5. Connection to Spring Data LDAP: Mapping Entries to Java Objects

With **Spring Data LDAP**, a Java class can be mapped using **`@Entry`**, **`@Id`**, and **`@Attribute`**. In the example below, the user has a valid STRUCTURAL class chain:

```java
package org.example.directory;

import javax.naming.Name;

import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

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
    private String uid;

    @Attribute(name = "cn")
    private String fullName;

    @Attribute(name = "sn")
    private String surname;

    @Attribute(name = "mail")
    private String email;

    public PersonEntry() {}

    public Name getDn() { return dn; }
    public void setDn(Name dn) { this.dn = dn; }
    public String getUid() { return uid; }
    public void setUid(String uid) { this.uid = uid; }
    public String getFullName() { return fullName; }
    public void setFullName(String fullName) { this.fullName = fullName; }
    public String getSurname() { return surname; }
    public void setSurname(String surname) { this.surname = surname; }
    public String getEmail() { return email; }
    public void setEmail(String email) { this.email = email; }
}
```

A data access repository can be declared as:

```java
package org.example.directory;

import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository extends LdapRepository<PersonEntry> {
}
```

Assuming Spring Boot is configured with LDAP base `dc=example,dc=org`, the `dn` field must be set consistently with the project's DN mapping. Example of building a DN with the builder API:

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

Name dn = LdapNameBuilder.newInstance("ou=people")
    .add("uid", "an")
    .build();
```

When saving, the library performs Java ↔ LDAP mapping according to annotations; the **LDAP server** is where schema enforcement happens. If `surname` is left empty, causing `sn` to be missing, or a class does not exist in the server schema, the write operation can still be rejected.

When adding an **AUXILIARY** class such as `posixAccount`, you must adjust the class list, mapped attributes, and corresponding required data. Do not add `posixAccount` to annotations just to gain an extra attribute without understanding the `uidNumber/gidNumber/homeDirectory` requirements and the schema installed on the server.

## 6. Creating Entries via LdapTemplate and Letting the Schema Validate

**LdapTemplate** is suitable when you want direct control over an entry's DN and attributes, such as importing data from another system. The following service snippet illustrates creating an `inetOrgPerson` entry:

```java
package org.example.directory;

import javax.naming.Name;
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Service;

@Service
public class PersonWriter {
    private final LdapTemplate ldapTemplate;

    public PersonWriter(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void createPerson(
            String uid, String commonName, String surname, String mail) {
        if (uid == null || !uid.matches("[a-zA-Z0-9._-]{1,64}")) {
            throw new IllegalArgumentException("invalid uid");
        }
        if (commonName == null || commonName.isBlank()
                || surname == null || surname.isBlank()) {
            throw new IllegalArgumentException("cn and sn are required");
        }

        Name dn = LdapNameBuilder.newInstance("ou=people")
            .add("uid", uid)
            .build();

        Attributes attributes = new BasicAttributes(true);
        BasicAttribute classes = new BasicAttribute("objectClass");
        classes.add("top");
        classes.add("person");
        classes.add("organizationalPerson");
        classes.add("inetOrgPerson");
        attributes.put(classes);

        attributes.put("uid", uid);
        attributes.put("cn", commonName);
        attributes.put("sn", surname);
        if (mail != null && !mail.isBlank()) {
            attributes.put("mail", mail);
        }

        ldapTemplate.bind(dn, null, attributes);
    }
}
```

This code illustrates two levels of validation:

1. **The application** validates `uid`, `cn`, and `sn` before sending to provide early input feedback. Use `LdapNameBuilder` to construct the RDN instead of concatenating DN strings manually.
2. **The LDAP server** validates classes, attribute syntax, write permissions, RDN, and all schema/ACL rules. Application-side checks **cannot replace** this step.

If creating a technical group rather than a user, choose an appropriate STRUCTURAL class such as **`groupOfNames`** with required `cn` and `member` (per standard schema), instead of attaching `groupOfNames` onto an `inetOrgPerson` entry. Those are two distinct core entry types.

### 6.1. Querying by objectClass

You can use **LdapQueryBuilder** to find entries declared as belonging to a class:

```java
import static org.springframework.ldap.query.LdapQueryBuilder.query;

import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;

List<String> fullNames = ldapTemplate.search(
    query().base("ou=people")
        .where("objectClass").is("inetOrgPerson"),
    (AttributesMapper<String>) attrs -> (String) attrs.get("cn").get()
);
```

This snippet belongs where an `ldapTemplate` variable is available. The filter corresponds to `(objectClass=inetOrgPerson)` and searches under the `ou=people` branch. To search by `uid` from user input, use **`where("uid").is(uid)`** so the framework escapes the filter value properly. Never build filters or DNs by concatenating untrusted string data.

Query results by objectClass depend on the actual classes and inheritance relationships in the schema; do not assume an arbitrary filter is handled identically across all directories.

## 7. Changing objectClass After Entry Creation

Object classes are not arbitrary tags that can be toggled on or off at any time:

- **Adding AUXILIARY:** may be allowed if the schema/DIT content rule permits it and **all new MUST attributes** are present. Send the `objectClass` addition and required attributes in the same LDAP Modify request when appropriate.
- **Removing AUXILIARY:** requires considering attributes permitted only by that class. Retaining an attribute no longer allowed by any class can cause the server to reject the modification.
- **Changing STRUCTURAL class:** is usually strictly restricted; some servers reject changing the structural type of an existing entry even if you try to modify `objectClass`. Do not design a feature that “converts a person into an organizationalUnit” with a single modify operation.
- **ABSTRACT:** is typically part of an inheritance chain. There is no business reason to use `top` in place of a real structural class.

When an entry must transition to a completely different structural type, design a migration workflow that validates schema, data, DN, references, and access permissions. Renaming a DN is not equivalent to changing the structural object class.

Operational attributes such as `structuralObjectClass` are usually server-managed and may appear only when operational attributes are explicitly requested; do not attempt to write this attribute directly.

## 8. Looking Up the Actual Schema on an LDAP Server

Object class definitions can differ between OpenLDAP, Active Directory, and other LDAP directories. Beyond RFC-defined classes, products may introduce proprietary classes or deployment-specific policies. When encountering errors, prioritize checking **the active schema on the server** rather than relying solely on an online example.

Many directories publish their schema DN via the **`subschemaSubentry`** operational attribute. Example using the `ldapsearch` tool:

```bash
# Query the Root DSE to find the published schema DN.
ldapsearch -LLL -x -H ldaps://ldap.example.org:636 \
  -D "uid=svc-read,ou=service-accounts,dc=example,dc=org" -W \
  -b "" -s base subschemaSubentry
```

Then use the exact DN returned (for example `cn=Subschema`, depending on the server) to read the definitions:

```bash
ldapsearch -LLL -x -H ldaps://ldap.example.org:636 \
  -D "uid=svc-read,ou=service-accounts,dc=example,dc=org" -W \
  -b "cn=Subschema" -s base \
  "(objectClass=subschema)" objectClasses attributeTypes
```

Keep these points in mind at this step:

- The schema DN and permission to read operational attributes vary across servers.
- **`objectClasses`** describes classes; **`attributeTypes`** describes attributes; additional related DIT rules may also exist.
- The server might not allow an application account to read the full schema. Ask the administrator for the exact versioned definitions if needed.
- The example uses LDAPS; verify certificates/CA and do not disable TLS verification for testing. The `-W` flag prompts for the password.

When integrating with Active Directory, keep in mind that **`objectCategory`** is a product-specific concept and cannot be treated as a synonym for the three LDAP schema kinds `ABSTRACT/STRUCTURAL/AUXILIARY`.

## 9. Common Schema Errors and Diagnosis

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| `objectClassViolation (65)` when adding a person | Missing `cn` or `sn`; incompatible class/attribute | Check `MUST/MAY` of the class and its parent classes |
| `objectClassViolation (65)` when adding `posixAccount` | Missing `uidNumber`, `gidNumber`, or `homeDirectory` | Check `MUST` of the AUXILIARY class and loaded schemas |
| `objectClassViolation (65)` when using two STRUCTURAL classes | Two core classes not in the same inheritance chain | Check `SUP` of each class |
| `undefinedAttributeType (17)` | Attribute not defined on the server | Check `attributeTypes` and schema configuration |
| `invalidAttributeSyntax (21)` or `constraintViolation (19)` | Invalid attribute value or constraint | Check attribute type syntax, size, and server limits |
| `objectClassModsProhibited (69)` | Attempting to change structural object class in a disallowed way | Avoid modifying entry type directly; design a migration |
| `noSuchObject (32)` | DN or parent branch does not exist | Check DN, base DN, and tree structure |
| `insufficientAccessRights (50)` | Bind account lacks permission to create/modify entry | Check ACLs; do not confuse permission errors with schema errors |

Error codes are standard LDAP result codes; **specific messages and error ordering depend on the directory**. A single payload with multiple errors may be rejected by one rule before the server checks the next.

For instance, if `objectClass: posixAccount` is reported as not found, the cause may be that **the schema class is not installed**, rather than `inetOrgPerson` always conflicting with `posixAccount`.

## 10. Testing Classes and Schema on a Directory

Test against a dedicated development directory with base **`dc=example,dc=org`**, branch **`ou=people`**, an account granted proper ACLs, and isolated data per run. With OpenLDAP, only test `posixAccount` after confirming the RFC 2307 schema is loaded. If using an embedded directory, understand that its schema and ACLs may differ from the target server.

| Test Case | Operation | Expected Result |
| --- | --- | --- |
| **Valid STRUCTURAL chain** | Create `top/person/organizationalPerson/inetOrgPerson` with `cn`, `sn`, `uid` | Entry created if DN, schema, and ACLs are valid |
| **Missing MUST** | Omit `sn` from a `person` entry | Server rejects due to schema violation |
| **Two unrelated STRUCTURAL classes** | Attach `person` and `organizationalUnit` | Server rejects |
| **Valid AUXILIARY addition** | Attach `posixAccount` and include all required attributes | Accepted if server permits the combination and class is in schema |
| **AUXILIARY missing MUST** | Attach `posixAccount` without `homeDirectory` | Server rejects |
| **Nonexistent attribute type** | Write an undefined attribute | Typically returns `undefinedAttributeType` |
| **Changing STRUCTURAL** | Attempt to switch the core class of an existing entry | Verify server policy; do not assume the command will succeed |
| **Repository read** | Save then query `PersonEntry` | Java data maps properly from LDAP attributes |
| **Write permission** | Operate using a read-only account | Server rejects write, even for a schema-valid payload |

Write integration tests with LDIF/fixtures and clear assertions for each case. When a test fails, log the **LDAP result code**, target DN, and sent classes (do not log passwords/sensitive attributes). Clean up entries after tests and never run class-change experiments on a production directory.

## 11. Common Misconceptions

**“Having three STRUCTURAL lines is wrong because each entry can only have one STRUCTURAL.”** Incorrect. An entry can list multiple STRUCTURAL classes **in the same inheritance chain**, such as `person → organizationalPerson → inetOrgPerson`. It may only have one valid **core structural branch**.

**“AUXILIARY can be used standalone.”** No. AUXILIARY adds attributes/capabilities to an entry that already has a STRUCTURAL class.

**“Declaring an extra objectClass automatically generates all its attributes.”** No. Object classes specify which data must or may be present; the application must supply required attributes unless the server has specific auto-generation rules.

**“Having an attribute in MAY means the user has permission to modify it.”** No. The schema defines data validity; ACLs and application permissions determine who can read/write.

**“@Entry in Spring Data LDAP creates a new schema.”** No. Annotations describe how data maps to a schema **already existing on the directory**. If an object class or attribute type is not defined by the server, Java mapping will not make the write valid.

**“Renaming a DN means changing the object class.”** No. The DN is the identifier/location; object classes describe the entry's type and data constraints.

## 12. Summary and Practice Exercises

An LDAP entry can have multiple `objectClass` values, but they must form a valid schema combination:

- **ABSTRACT** provides the inheritance foundation, typically `top`.
- **STRUCTURAL** defines the core entry type; structural classes present must lie within **a single valid inheritance chain**.
- **AUXILIARY** adds attributes/capabilities to an entry with a structural class; **MUST/MAY** requirements and server policies still apply.

When working with a **Spring Data LDAP repository** or **LdapTemplate**, determine the DN, `objectClass` chain, required attribute set, and connecting account permissions **before writing**. The directory server is the final authority for schema validation; Java mapping and validation only help catch errors early.

**Exercises:**

1. Explain why `top + person + organizationalPerson + inetOrgPerson` is a valid combination while `top + person + organizationalUnit` is invalid.
2. For an `inetOrgPerson` entry, remove `sn` while keeping `cn`. Predict the error type and explain which inheritance rule is violated.
3. Add `posixAccount` to a user entry. List the `MUST` attributes to check and explain why adding just the line `objectClass: posixAccount` is not enough.
4. Use Spring Data LDAP to map `PersonEntry`, create a valid entry, and read it back via the repository. Compare the actual DN, objectClass, and attributes.
5. Query `subschemaSubentry` on a test directory to find the definitions of `person`, `inetOrgPerson`, and `posixAccount` if available. Analyze any differences from the examples in this lesson.

### References

- [RFC 4512 — Lightweight Directory Access Protocol (LDAP): Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512) — definitions of object classes, schemas, and structural/auxiliary/abstract rules.
- [RFC 4519 — LDAP: Schema for User Applications](https://www.rfc-editor.org/rfc/rfc4519) — basic classes and attributes such as `person` and `organizationalPerson`.
- [RFC 2798 — Definition of the inetOrgPerson LDAP Object Class](https://www.rfc-editor.org/rfc/rfc2798) — definition of `inetOrgPerson`.
- [RFC 2307 — Using LDAP as a Network Information Service](https://www.rfc-editor.org/rfc/rfc2307) — example of the `posixAccount` schema.
- [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/) and [Spring LDAP Reference](https://docs.spring.io/spring-ldap/reference/) — mapping entries, querying, and performing LDAP operations in Java.
