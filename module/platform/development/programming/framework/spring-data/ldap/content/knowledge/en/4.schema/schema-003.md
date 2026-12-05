# Inheritance Relationships Between Object Classes

> **Chapter:** Schema  
> **Scope:** SPRING_DATA_LDAP — accessing LDAP with Spring Data LDAP, mapping directory tree entries to Java objects, querying with `LdapRepository`/`LdapTemplate`, and performing CRUD according to the directory server's schema.

In LDAP, an entry does not only have a name and attribute values; it also declares one or more `objectClass` values to indicate which types of objects the entry belongs to. **Object classes** can **inherit** from one another: a subclass receives the required and allowed attributes of its parent class and adds its own rules. This allows many entry types to share standard definitions without repeating the entire structure.

For example, an employee account can belong to `inetOrgPerson`, which inherits from `organizationalPerson`, which in turn inherits from `person` and `top`. Because `person` requires `cn` and `sn`, an `inetOrgPerson` entry must still satisfy those requirements even though `inetOrgPerson`'s own definition does not repeat them.

Understanding inheritance relationships helps explain **why the server rejects an entry missing an attribute**, **why two structural object classes cannot be arbitrarily combined**, and **why the `@Entry` annotation in Java must align with the deployed LDAP schema**.

## 1. Distinguishing Object Class, Attribute Type, and Entry

Three related concepts serve distinct roles:

| Concept | Question it answers | Example |
|---|---|---|
| **Attribute type** | What is the attribute's name, syntax, and matching rule? | `cn`, `sn`, `uid`, `mail` |
| **Object class** | What type is the entry, and which attributes are required and allowed? | `person`, `inetOrgPerson`, `groupOfNames` |
| **Entry** | What values does a specific record hold and where is it located in the DIT? | `uid=lan,ou=people,dc=example,dc=org` |

An entry typically has a **multivalued** `objectClass` attribute:

~~~ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Tran Thi Lan
sn: Tran
mail: lan@example.org
~~~

The `objectClass` lines here are **entry data values**. They are not schema creation statements. The directory server must already have definitions for the corresponding classes, and it may enforce additional constraints from policies or schemas installed on the server.

Make sure to distinguish:

- `objectClass` (singular) is an **entry attribute** used to declare the classes applying to the entry.
- `objectClasses` (plural) is an **attribute in the subschema entry** containing the directory's object class definitions.
- `objectClasses` in `@Entry(objectClasses = {...})` is a **Java annotation parameter** used for mapping; it cannot automatically create object classes on the server.

## 2. Inheritance Is Declared via SUP

In an LDAP schema, each object class has a name/OID and can reference its parent class via **`SUP`** (superior object class). Simplified example of a schema definition representation:

~~~text
( 2.5.6.6 NAME 'person'
  SUP top
  STRUCTURAL
  MUST ( sn $ cn )
  MAY ( userPassword $ telephoneNumber $ seeAlso $ description ) )
~~~

This definition means:

- `2.5.6.6` is the OID of the `person` class.
- `NAME 'person'` provides the human-readable name.
- `SUP top` states that `person` inherits from `top`.
- `STRUCTURAL` identifies this as a structural class.
- `MUST ( sn $ cn )` requires the entry to have surname and common name.
- `MAY (...)` allows the listed attributes, though they are not required.

**A subclass inherits all attribute constraints from its parent classes.** Therefore, to know what an `inetOrgPerson` entry requires, reading the `inetOrgPerson` definition alone is not enough; you must follow `SUP` links and aggregate attributes across the entire inheritance chain.

Common RFC class diagram:

~~~mermaid
flowchart TD
    TOP["top<br/>ABSTRACT"]
    PERSON["person<br/>STRUCTURAL<br/>MUST: cn, sn"]
    ORG["organizationalPerson<br/>STRUCTURAL<br/>adds organizational attributes"]
    INET["inetOrgPerson<br/>STRUCTURAL<br/>adds uid, mail..."]
    TOP --> PERSON
    PERSON --> ORG
    ORG --> INET
~~~

An LDAP server may support additional vendor- or organization-specific classes; that is why you must inspect **the schema running on the actual server** rather than assuming every directory shares the exact same class hierarchy.

## 3. Three Object Class Categories and Inheritance Rules

LDAP classifies object classes into **ABSTRACT**, **STRUCTURAL**, and **AUXILIARY**.

| Category | Role | Valid inheritance per schema model | Example |
|---|---|---|---|
| **ABSTRACT** | Defines a foundation for other classes to build upon | From an abstract class | `top` |
| **STRUCTURAL** | Defines the primary structural type of an entry | From an appropriate structural or abstract class | `person`, `inetOrgPerson`, `groupOfNames` |
| **AUXILIARY** | Adds attributes/capabilities to an entry that has a structural class | From an appropriate auxiliary or abstract class | `simpleSecurityObject` on servers supporting the corresponding schema |

**ABSTRACT:** `top` is the base class for many object classes. You cannot declare a business entry with only `top` and expect it to be a valid user or group. A normal entry needs an appropriate structural class.

**STRUCTURAL:** an entry must have a consistent **structural object class inheritance chain**. For example, `person → organizationalPerson → inetOrgPerson` forms a chain. You cannot arbitrarily combine `inetOrgPerson` and `groupOfNames` as two independent structural branches on the same entry.

**AUXILIARY:** an auxiliary class adds attributes/capabilities permitted by the schema; it does not replace the need for a structural class. The directory server may also apply **DIT content rules** or custom policies to govern which auxiliary classes can be used on a particular structural entry.

> **Note:** Inheritance does not mean “just add every class to `objectClass` and the entry will be valid.” The server checks class kinds, `SUP` relationships, attribute sets, syntax, and other tree/directory constraints.

## 4. End-to-End Example: top → person → organizationalPerson → inetOrgPerson

Standard chain for representing a user:

~~~text
top
  └── person
        └── organizationalPerson
              └── inetOrgPerson
~~~

### The `top` Class

`top` is the base abstract object class. Its standard definition includes a requirement for the `objectClass` attribute, which identifies the classes of an entry.

### The `person` Class

`person` is a structural class inheriting from `top` and requiring:

- `cn`: common name, display name.
- `sn`: surname, family name per schema intent.

`person` also allows attributes such as `telephoneNumber`, `description`, and `userPassword` in the standard model. Being **allowed** does not mean the application needs to store all of them.

### The `organizationalPerson` Class

`organizationalPerson` inherits from `person`, adding attributes suited for organizational context, such as `title`, `ou`, and related details. Because it is a subclass, the entry must still have `cn` and `sn`.

### The `inetOrgPerson` Class

`inetOrgPerson` inherits from `organizationalPerson`, extending the user model for networked application environments. Attributes like `uid`, `mail`, or `employeeNumber` are commonly permitted by the `inetOrgPerson` definition.

| Class in chain | Class kind | `SUP` relation | Typical applied constraints |
|---|---|---|---|
| `top` | ABSTRACT | None in this chain | Has `objectClass` |
| `person` | STRUCTURAL | `top` | `cn`, `sn` are MUST |
| `organizationalPerson` | STRUCTURAL | `person` | Retains `cn`/`sn`; adds organizational attributes |
| `inetOrgPerson` | STRUCTURAL | `organizationalPerson` | Retains all parent MUSTs; adds attributes such as `uid`/`mail` |

When a Java model uses `inetOrgPerson`, you must read **this entire chain** to know the required attributes. Looking only at the `@Attribute` annotations present in the Java entity is not sufficient.

## 5. How Are MUST/MAY Inherited?

Attribute constraints can be understood as a set union:

~~~text
Effective MUST of class C
  = MUST declared on C
  + MUST inherited from parent classes of C

Effective MAY of class C
  = MAY declared on C
  + MAY inherited from parent classes of C
~~~

The `+` sign here denotes set union, **not** arithmetic addition. Other classes applied to the entry, especially auxiliary classes, can also add required or allowed attributes according to schema rules.

Example for `inetOrgPerson`:

| Attribute | Source or reason for validity | Required? |
|---|---|---|
| `objectClass` | From base class `top` | Yes, per object class model |
| `cn` | `person` | Yes |
| `sn` | `person` | Yes |
| `title` | Organizational attribute in parent class chain | No |
| `uid` | Permitted by `inetOrgPerson` | Not by `inetOrgPerson` MUST, but needed if `uid` is used as the RDN |
| `mail` | Permitted by `inetOrgPerson` | No |
| `employeeNumber` | Permitted by `inetOrgPerson` | No |

**Distinguish “allowed” from “valid”:** a `mail` value may be allowed by the class and still have to satisfy attribute syntax, matching rules, and other policies. A `uid` may be allowed but is not automatically unique across the entire directory; DNs must be defined and managed separately.

An attribute declared `MAY` by a parent class **does not lose permission to be used** when an entry is mapped as a subclass. Likewise, a `MUST` attribute from a parent class **does not become optional** merely because the subclass does not repeat it.

### Valid Entry Example

~~~ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Tran Thi Lan
sn: Tran
title: Software Engineer
mail: lan@example.org
~~~

This entry represents a user whose most specific structural class is `inetOrgPerson`. In the example tree structure, `uid` is both an attribute allowed by the class and the attribute used in the Relative Distinguished Name (RDN) `uid=lan`.

### Missing MUST Example

~~~ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Tran Thi Lan
mail: lan@example.org
~~~

This entry is missing `sn`. Even though `inetOrgPerson` does not repeat `MUST sn` in its own definition, a schema-enforcing server still checks the requirement inherited from `person` and may reject the Add with `objectClassViolation (65)`.

### Disallowed Attribute Example

If an entry declares only `person` and `top` but contains `mail`, the standard `person` schema does not itself allow the `mail` attribute. The server may reject it because the attribute falls outside the applied classes. The fix is to choose a class suited to the data's purpose, not to add the attribute in Java and expect the server to relax its schema.

## 6. Why Cannot an Entry Have Two Independent Structural Classes?

Every normal LDAP entry must conform to a single **structural inheritance chain**. If an entry uses:

~~~text
top
├── person
│   └── organizationalPerson
│       └── inetOrgPerson
└── groupOfNames
~~~

then `inetOrgPerson` and `groupOfNames` belong to two structural branches that do not lie on the same inheritance chain. Combining them on the same entry just to gain the `member` attribute is not a valid way to define data.

**Structurally invalid** example:

~~~ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
objectClass: groupOfNames
uid: lan
cn: Tran Thi Lan
sn: Tran
member: uid=binh,ou=people,dc=example,dc=org
~~~

`groupOfNames` is also a structural class (inheriting from `top`), not an “extra attribute bundle for users.” The server checks the consistency of the structural chain and may reject the change with an object-class-related error.

### Proper Model: Person and Group Are Two Separate Entries

~~~ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Tran Thi Lan
sn: Tran

dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: developers
member: uid=lan,ou=people,dc=example,dc=org
~~~

The group holds **references to member DNs** via `member`. That is different from mixing two structural classes on the same entry.

Note: DN syntax on `member` does not automatically guarantee that the member entry always exists. Referential integrity and updating `member` when a user's DN changes depend on server features or business workflows.

## 7. Auxiliary Object Classes: Extending the Valid Way

When an entry already has a structural class like `inetOrgPerson` but needs a group of attributes from another schema, LDAP provides **AUXILIARY object classes**. An auxiliary class can be declared alongside a valid structural class if permitted by the server's schema and DIT content rules.

Conceptual example:

~~~text
top (ABSTRACT)
└── person (STRUCTURAL)
    └── organizationalPerson (STRUCTURAL)
        └── inetOrgPerson (STRUCTURAL)

appBadgeAttributes (AUXILIARY, organization-defined)
    └── can add appBadgeId if permitted by the schema
~~~

The names `appBadgeAttributes` and `appBadgeId` are **illustrative only**; they are not built-in standard classes or attributes. To use them in practice, a directory administrator must register an appropriate OID, define the attribute types and auxiliary class, deploy the schema properly, and verify that the server permits that auxiliary class on the target entries.

When an auxiliary class adds `MUST` attributes, its required attributes also become required for entries using that class. AUXILIARY does not mean “all of its attributes are MAY.”

**Do not use adding `extensibleObject` as a default shortcut** to bypass schema design. Some directories support this auxiliary class, but overly broad extensions can undermine consistency and interoperability. Look for an appropriate standard object class first; only define extensions when there is a clear data requirement.

## 8. Object Class Inheritance Is Not Java Class Inheritance

Java learners may find `person → inetOrgPerson` reminiscent of `class Child extends Parent`. The two mechanisms share the general idea of reuse, but they are not the same thing:

| LDAP object class inheritance | Java class inheritance |
|---|---|
| Defined and enforced by the directory schema | Handled by the compiler/JVM and libraries |
| Specifies MUST/MAY attributes and structural/auxiliary kinds | Specifies fields, methods, interfaces, and Java behavior |
| An entry has a multivalued `objectClass` | A Java object has a single runtime type and Java hierarchy |
| Can extend an entry with an appropriate auxiliary class | Can use interfaces/composition and Java inheritance |
| Schema changes must be deployed on the directory server | Java class changes require building/deploying the application |

**Key takeaway:** creating `class Employee extends Person` in Java **does not** create an LDAP object class named `Employee`. Changing `@Entry(objectClasses = ...)` also **does not** cause the LDAP server to create a new class. You must actively keep the two models aligned.

When mapping a Java class for an entry, the application should treat the entity as a representation of an **existing LDAP entry**, whose schema is managed by the directory.

## 9. Mapping an Inheritance Chain in Spring Data LDAP

Example of a user entity:

~~~java
import javax.naming.Name;

import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=people",
    objectClasses = {
        "top",
        "person",
        "organizationalPerson",
        "inetOrgPerson"
    }
)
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

    public DirectoryPerson() {
    }

    // Add getters/setters as needed for mapping.
}
~~~

Here:

- `@Entry(base = "ou=people")` places the entity mapping branch relative to the `ContextSource` base.
- `@Entry(objectClasses = {...})` explicitly lists the class set the entity expects to use, comprising the structural chain `top → person → organizationalPerson → inetOrgPerson`.
- `@Id` maps the entry's DN; the DN determines its position in the directory tree.
- `@Attribute(name = "cn")` and `@Attribute(name = "sn")` correspond to the two required attributes inherited from `person`.
- `@Attribute(name = "uid")` and `@Attribute(name = "mail")` map attributes permitted by `inetOrgPerson`.

This example focuses only on object class mapping; in implementation, you must complete the accessors, construct DNs properly, and handle missing data scenarios appropriately for the library and version in use.

### Repository Working with Entries of the Matching Classes

~~~java
import java.util.List;
import org.springframework.data.ldap.repository.LdapRepository;

public interface DirectoryPersonRepository
        extends LdapRepository<DirectoryPerson> {

    List<DirectoryPerson> findByUid(String uid);

    List<DirectoryPerson> findBySurname(String surname);
}
~~~

The name `findBySurname` uses the Java field name `surname`, while `@Attribute(name = "sn")` specifies the corresponding LDAP attribute name. The repository uses ODM metadata and the configured context to construct LDAP operations.

If an entry currently only has `person` while the application declares an `inetOrgPerson` mapping, check how the repository filters object classes and how data is read/written. Never assume every entry with `cn` and `sn` is an `inetOrgPerson`.

### Searching by objectClass with LdapTemplate

~~~java
import java.util.List;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

public class DirectoryPersonSearch {

    private final LdapTemplate ldapTemplate;

    public DirectoryPersonSearch(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findNamesByUid(String uid) {
        LdapQuery ldapQuery = query()
                .base("ou=people")
                .attributes("cn")
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(uid);

        return ldapTemplate.search(
                ldapQuery,
                (AttributesMapper<String>) attrs ->
                        (String) attrs.get("cn").get()
        );
    }
}
~~~

The condition `objectClass=inetOrgPerson` restricts results to entries marked with this class. Because `inetOrgPerson` inherits from `person`, it satisfies `person`'s constraints. However, a plain `person` entry **does not automatically become** an `inetOrgPerson` and may be excluded by the filter.

Use `LdapQueryBuilder` or Spring LDAP's filter API when passing user input into queries; avoid concatenating filter strings directly because it can introduce syntax errors or LDAP injection. Also choose a search base and scope suited to data boundaries and check the bind account's ACLs.

## 10. Relationship Between objectClass, DN, and DIT

These factors are often learned together but serve different purposes:

| Factor | Governs |
|---|---|
| **Object class** | Which attributes are MUST/MAY, structural/auxiliary kind |
| **Attribute type** | Syntax, multivaluedness, and matching rules of each attribute |
| **DN/RDN** | How the entry is named and under which parent it sits |
| **DIT/Name form** | Tree structure and entry naming rules, if enforced by the directory |
| **ACL** | What a user or service account is allowed to read/modify |

For example, `inetOrgPerson` permits `uid`, but the schema does not by default force every `inetOrgPerson` to use `uid` as its RDN. A system may use `cn=Tran Thi Lan,ou=people,...` or `uid=lan,ou=people,...` if naming rules permit it and the entry satisfies the corresponding constraints.

Similarly, an entry with a valid object class chain still cannot be placed under an arbitrary branch if the directory server enforces DIT content/structure rules or custom policies. A class allowing `mail` does not mean the bind account has permission to modify `mail`.

## 11. Why Should You Not Arbitrarily Change a Structural Object Class?

Suppose a system initially has a `person` entry and later wants to change it to `inetOrgPerson`. Because `inetOrgPerson` is a **more specific structural class**, this is not as simple as adding a `mail` attribute.

In the standard LDAP model, an entry's **structural object class** is fixed at creation time and is not an attribute that can be arbitrarily altered via Modify. A directory server may reject changing the structural chain after an entry already exists, even if the new class inherits from the old one. On servers supporting the `structuralObjectClass` operational attribute, the server manages that value; applications do not write it directly like a normal field.

If you need to transition the user model:

1. Identify the current class, target class, and all MUST/MAY attributes of both chains.
2. Check whether the server permits such a change; do not assume `modifyAttributes` can change a structural class.
3. If unsupported, design a controlled **migration** following directory procedures, covering DN, attributes, group memberships, references, and permissions.
4. Back up and test on an isolated directory before applying to real data.
5. Verify the resulting entries and references from other applications.

Adding or removing an **auxiliary object class** may have its own rules and must also be allowed by the server. Do not equate this operation with changing a structural class.

**Similarly in Java:** updating `@Entry(objectClasses = {...})` and calling `repository.save(...)` does not replace a schema/data migration plan and may result in write errors.

## 12. Reading the Actual Schema on a Directory Server

Common object class names do not guarantee identical definitions across all deployments. To see what a class inherits from, query the **subschema entry** published by the server.

Basic workflow:

1. Connect using an account authorized to read schema information, preferring LDAPS/StartTLS with a valid certificate.
2. Read `subschemaSubentry` on an entry within the scope you want to inspect; this value points to the DN of the subschema entry.
3. Read the `objectClasses` and `attributeTypes` attributes on that subschema entry.
4. Find the class name in use and trace `SUP` to its parent classes.
5. Aggregate MUST/MAY across the entire chain and cross-check attribute type syntaxes and any additional rules.

Example `ldapsearch` command to inspect the class definition of a known entry (paths and accounts are illustrative only):

~~~bash
ldapsearch -LLL -x \
  -H ldaps://ldap.example.org:636 \
  -D "uid=svc-reader,ou=services,dc=example,dc=org" -W \
  -b "uid=lan,ou=people,dc=example,dc=org" \
  -s base "(objectClass=*)" objectClass subschemaSubentry
~~~

Once you have the `subschemaSubentry` DN from the output, perform a base-scope query at that DN:

~~~bash
ldapsearch -LLL -x \
  -H ldaps://ldap.example.org:636 \
  -D "uid=svc-reader,ou=services,dc=example,dc=org" -W \
  -b "cn=schema" -s base \
  "(objectClass=*)" objectClasses attributeTypes
~~~

`cn=schema` in the second command is **only an example DN**: you must replace it with the actual `subschemaSubentry` value retrieved, rather than assuming every server uses the same DN. Depending on permissions, the server may withhold certain definitions or use its own schema administration mechanism. On Active Directory, class and attribute models can differ from OpenLDAP; do not assume `inetOrgPerson` is the default login model on every server.

### Observing an Entry's Class

Some directories expose `structuralObjectClass` as an operational attribute. You can explicitly request this attribute when reading an entry:

~~~bash
ldapsearch -LLL -x \
  -H ldaps://ldap.example.org:636 \
  -D "uid=svc-reader,ou=services,dc=example,dc=org" -W \
  -b "uid=lan,ou=people,dc=example,dc=org" \
  -s base "(objectClass=*)" objectClass structuralObjectClass
~~~

If the attribute does not appear, that does not necessarily mean the class does not exist: it may depend on server implementation or permission to read operational attributes.

## 13. Common Errors When Using Inherited Object Classes

| LDAP Result Code | Related Situation | What to Check |
|---|---|---|
| `objectClassViolation (65)` | Missing inherited MUST, disallowed attribute, invalid class combination | Read current classes, `SUP`, MUST/MAY, and structural kind |
| `undefinedAttributeType (17)` | Attribute is not defined in the schema | Check spelling and `attributeTypes` |
| `invalidAttributeSyntax (21)` | Value does not match attribute type syntax | Check syntax of `uid`, DN, numbers, timestamps, etc. |
| `namingViolation (64)` | Entry name or position violates naming rules | Check RDN, parent, name forms/DIT rules |
| `objectClassModsProhibited (69)` | Server forbids modifying object classes in the requested way | Check structural chain modification and server policies |
| `insufficientAccessRights (50)` | Caller lacks permission to read/write attribute | Check ACLs, even when the schema permits the attribute |

One error does not necessarily map to a single result code across all servers. Read the LDAP server's diagnostic message whenever possible, but do not log passwords or entire sensitive entries.

### Scenario A: Missing Required Attribute in a Parent Class

The application creates an `inetOrgPerson` with only `uid` and `mail`. Because `person` requires `cn` and `sn`, the server may return `objectClassViolation`. The fix is to **provide the required data**, not remove `person` from the class list to bypass the constraint.

### Scenario B: Attaching an Unrelated Structural Class

The application adds `groupOfNames` to an `inetOrgPerson` entry simply because it wants to use the `member` attribute. This violates the structural class model. The fix is to create a separate group entry or use a schema-valid auxiliary class if the actual goal is extending user attributes.

### Scenario C: Java Entity Has a Field Unknown to the Server

The application adds `@Attribute(name = "employeeBadge")`, but the server has no `employeeBadge` attribute type. Adding a Java field does not extend the schema; you must use an appropriate standard attribute or deploy a controlled schema extension.

### Scenario D: Updating an Existing Structural Class

A script changes `objectClass: person` to `objectClass: inetOrgPerson` on an older entry. Depending on the server, the operation may be rejected due to structural class constraints. Never test this directly against production data; investigate the migration mechanism supported by the directory.

## 14. Object Class Inheritance and Query Security

Class relationships are commonly used in LDAP filters:

~~~text
(&(objectClass=inetOrgPerson)(uid=lan))
~~~

This filter asks the server to find entries with class `inetOrgPerson` and `uid=lan` within the selected search base/scope. Because `objectClass` is an attribute of the entry, the filter does not expand the base DN or bypass ACLs. A directory with multiple users sharing `uid=lan` in different OUs can still return multiple results.

Essential practices when combining schema with Spring Data LDAP:

- Choose a narrow **search base** aligned with function, such as `ou=people` or a tenant-scoped OU.
- Use `LdapQueryBuilder` to escape filter values and avoid concatenating user input directly into LDAP expressions.
- Inspect the schema to know which object class truly represents the target data.
- Use **LDAPS or StartTLS** with certificate verification, especially when binding with an account authorized to read personal information.
- Restrict service account privileges; a schema allowing an attribute **does not** mean every account can read or modify it.
- Do not confuse object classes with authorization groups. `groupOfNames` is a group entry type; membership and application permissions must be determined via membership, ACLs, or dedicated authorization mechanisms.

For example, `objectClass=inetOrgPerson` only confirms that the entry is a user entry according to the schema. It **does not** establish that the account has admin privileges, is active, or has an authenticated password.

## 15. Integration Testing Inheritance Relationships

A unit test mocking `LdapRepository` cannot prove that the directory server enforces the schema properly. Set up an **isolated test directory** with a schema matching the target environment and execute real Add/Search/Modify operations.

Cases to test:

| Scenario | Entry/Operation | Expected Result |
|---|---|---|
| Valid per `inetOrgPerson` chain | Has `cn`, `sn`, and appropriate naming attributes | Add succeeds if DN, ACLs, and other constraints are valid |
| Missing inherited MUST | Omit `sn` while keeping `inetOrgPerson` | Server rejects per schema |
| `person` class only | Has `cn` and `sn`, no `mail` | Valid if DN/ACLs allow |
| Attribute outside class | Use `mail` in an entry with only `person` | Server rejects if no other class/rule permits it |
| Two independent structural classes | Combine `inetOrgPerson` with `groupOfNames` | Server rejects |
| Subclass filter | Search `(objectClass=inetOrgPerson)` | Returns entries of the matching type, not automatically all `person` entries |
| Valid auxiliary | Add an installed and permitted auxiliary class | Succeeds if MUST/DIT rules are satisfied |
| Undefined attribute | Write `employeeBadge` when absent from schema | Server rejects with a schema error |
| Modify structural class | Modify the structural chain of an existing entry | Verify the restriction/prohibition behavior of your directory server |

Sample test workflow:

1. Initialize a test LDAP instance, load the required standard classes, and create parent DN `dc=example,dc=org` and `ou=people`.
2. Create a valid `inetOrgPerson` entry; query it back with a repository or `LdapTemplate` to verify mapping.
3. Attempt to create an entry missing `sn` and verify the operation is rejected.
4. Create a plain `person` entry and verify the `(objectClass=inetOrgPerson)` filter does not return it.
5. Attempt to attach `groupOfNames` to the same entry and verify the appropriate error.
6. Capture server errors to cross-check against `objectClassViolation` or another returned result code.
7. Clean up test data; never run intentional schema-violation tests using accounts on a production directory.

In particular, verify that the test directory has **schema checking enabled**. If the test server permits malformed entries due to an overly permissive configuration, tests will not reflect production behavior.

## 16. Mistakes to Avoid

- **“A subclass can drop a parent class's MUST attribute.”** No. Inherited requirements remain in effect.
- **“Declaring `inetOrgPerson` in Java is enough to create the schema.”** No. The server must have the class definition and related attribute types.
- **“`MAY` means an attribute is valid with any value.”** No. The attribute type still governs syntax and value properties.
- **“Adding two structural classes grants all fields from both types.”** No. They must belong to a single consistent structural chain.
- **“Auxiliary classes cannot have MUST attributes.”** No. Auxiliary classes can also require attributes.
- **“Every Java field corresponds to a valid attribute.”** No. Java fields are just mappings; the directory server enforces the schema.
- **“`objectClass=person` is the entire identity of a user entry.”** No. Subclasses, extra attributes, and multiple classes may apply.
- **“Changing a structural class is just a normal update operation.”** No. Structural classes are generally fixed when the entry is created and require migration planning.
- **“Having `objectClass=inetOrgPerson` means the user can log in and has application permissions.”** No. Credentials, account status, and permissions are handled by separate mechanisms.

## 17. Hands-On Exercise

**Context:** An HR system uses Spring Data LDAP to store accounts under `ou=people,dc=example,dc=org`. Previously the team only knew `person`; now they want to store `uid` and `mail` and search via `LdapRepository`.

Tasks:

1. Redraw the `top → person → organizationalPerson → inetOrgPerson` inheritance chain and label each class as ABSTRACT or STRUCTURAL.
2. Inspect the server schema to find `SUP`, `MUST`, and `MAY` for `person` and `inetOrgPerson`.
3. Create an LDIF for employee `uid=lan` with `cn`, `sn`, `uid`, and `mail`.
4. Omit `sn`, try adding it to a test directory, and explain why it fails.
5. Create a `DirectoryPerson` entity with `@Entry`, `@Id`, and `@Attribute` matching the schema.
6. Create `DirectoryPersonRepository.findByUid("lan")` and verify the result.
7. Create an entry belonging only to `person`; run the `(objectClass=inetOrgPerson)` filter and explain why it is excluded from the results.
8. Create a separate `groupOfNames` entry referencing Lan's DN via `member`; demonstrate why `groupOfNames` must not be added to Lan's entry.
9. Write a brief plan for a future custom attribute `appBadgeId`: what must be defined in the schema, whether to use an auxiliary class or an existing attribute, and what tests are needed before deployment?

**Completion criteria:** you can explain `SUP` relationships, structural chain validity, MUST/MAY inheritance, and the impact of schema decisions on Java repository operations.

## 18. Takeaways and References

**Object class inheritance determines how an entry type inherits constraints from its parent types.** With `inetOrgPerson`, the chain `top → person → organizationalPerson → inetOrgPerson` explains why `cn` and `sn` remain required. An entry cannot arbitrarily combine structural classes from different chains; auxiliary classes provide a separate extension mechanism that must also conform to the server schema.

In Spring Data LDAP, `@Entry`/`@Attribute` describe application-level mapping; `LdapRepository` and `LdapTemplate` execute queries and CRUD; and the directory server is responsible for enforcing schema and access rights. When errors occur, check **objectClass → SUP → MUST/MAY → attribute syntax → DN/DIT → ACL** before modifying entities or filters.

Foundational references:

- [RFC 4512 — LDAP: Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512): definitions of object classes, the three categories ABSTRACT/STRUCTURAL/AUXILIARY, `SUP` relationships, and schema rules.
- [RFC 4519 — LDAP: Schema for User Applications](https://www.rfc-editor.org/rfc/rfc4519): `top`, `person`, `organizationalPerson`, `groupOfNames`, and standard attribute types.
- [RFC 2798 — Definition of the inetOrgPerson LDAP Object Class](https://www.rfc-editor.org/rfc/rfc2798): the `inetOrgPerson` class and extended attributes.
- [RFC 4517 — LDAP: Syntaxes and Matching Rules](https://www.rfc-editor.org/rfc/rfc4517): attribute type syntaxes and matching rules.
- [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/): entity mapping and repositories.
- [Spring LDAP Reference](https://docs.spring.io/spring-ldap/reference/): `LdapTemplate`, `LdapQueryBuilder`, and directory operations.
