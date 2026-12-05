# The Role of Schema in Directory Data

> **Chapter:** Schema  
> **Scope:** Spring Data LDAP — accessing an LDAP directory service with repositories and mapping hierarchical entries to Java objects.

In a relational database, tables and constraints tell the application what data can be stored. In LDAP, the **schema** plays a similar role at the level of describing entry types, allowed attributes, and rules for values. However, LDAP also organizes entries into a **Directory Information Tree** (DIT), so you must understand **an entry's position in the tree** and **an entry's valid structure** separately.

When working with Spring Data LDAP, understanding the schema is essential for designing the Java model correctly, adding/modifying entries successfully, building appropriate queries, and explaining errors returned by the directory server.

## 1. What Is a Schema and What Problem Does It Solve?

An **LDAP schema** is the set of definitions that a directory server uses to understand and validate directory data, including:

- **Attribute type:** attribute name/identifier (for example `cn`, `sn`, `uid`, `mail`), value type, matching rules, and other characteristics.
- **Object class:** entry type, inheritance relationships, required attributes (**MUST**), and allowed attributes (**MAY**).
- **Syntax and matching rule:** valid value representation and how the server compares values when performing filter/search operations.
- **Additional schema definitions:** depending on the directory server, these may include name forms, DIT content rules, and other rules.

For example, an entry representing a person of class `person` requires `cn` (common name) and `sn` (surname). If the application only sends `cn`, the server may reject the entry creation because it violates the required attribute constraint.

A schema provides three direct benefits:

1. **Data consistency:** entries of the same type conform to a defined attribute contract.
2. **Interoperability:** multiple LDAP clients can understand standard attributes and object classes with the same meaning.
3. **Early error detection:** add or modify operations that do not conform to the schema are checked by the directory server and return an error.

**Limitations to remember:** a schema does not automatically create search indexes, does not determine access permissions, does not by default guarantee global `uid` uniqueness across the directory, and does not guarantee that `mail` is an existing email address. Those tasks may require separate policies, features, or validation mechanisms from the server or application.

## 2. Distinguishing Schema, DIT, DN, and Entry

Consider a simple directory tree:

~~~text
dc=example,dc=org
├── ou=people
│   └── uid=lan
└── ou=groups
    └── cn=developers
~~~

The user record has the full **DN** (Distinguished Name):

~~~text
uid=lan,ou=people,dc=example,dc=org
~~~

| Concept | Answers the question | Example |
|---|---|---|
| **DIT** | Where are entries arranged, and in what parent–child relationships? | `ou=people` is under `dc=example,dc=org` |
| **DN** | By what path in the tree is a specific entry identified? | `uid=lan,ou=people,dc=example,dc=org` |
| **RDN** | How is the entry named relative to its parent entry? | `uid=lan` |
| **Entry** | What attributes and values does the existing record contain? | `uid`, `cn`, `sn`, `mail`, `objectClass` |
| **Schema** | Which object classes, attributes, and values are valid? | `inetOrgPerson` inherits the requirements of `person` |

The DN represents **position and name**; the schema represents **valid data shape**. A syntactically valid DN does not guarantee that an entry exists at that DN, and an entry with all schema-compliant attributes is not guaranteed to be allowed in every location if the server enforces additional DIT rules.

The attribute used in the RDN (such as `uid`) must be allowed by the entry's schema, and its naming value must be consistent with the entry. Changing an RDN/DN is a rename or move operation, which has a different meaning from updating a regular field.

## 3. Object Class: The Contract of Each Entry Type

Each LDAP entry has a multivalued `objectClass` attribute describing the classes the entry belongs to. Classes have inheritance relationships through `SUP` (superior class).

Three main categories:

| Category | Meaning | Example |
|---|---|---|
| **ABSTRACT** | Base class for other classes to inherit from; not used independently as an entry's structural class | `top` |
| **STRUCTURAL** | Defines the primary structural type of an entry | `person`, `organizationalPerson`, `inetOrgPerson` |
| **AUXILIARY** | Adds capabilities/attributes to an entry that already has a structural class, if permitted | Auxiliary classes defined by the server's schema |

A typical entry has **one structural object class inheritance chain**. You cannot arbitrarily combine two unrelated structural classes just to obtain attributes from both.

Common inheritance example:

~~~text
top                           (ABSTRACT)
└── person                    (STRUCTURAL)
    └── organizationalPerson  (STRUCTURAL)
        └── inetOrgPerson     (STRUCTURAL)
~~~

In the standard schema, `person` requires at least:

~~~text
objectClass: person
MUST: cn, sn
MAY: userPassword, telephoneNumber, seeAlso, description
~~~

`organizationalPerson` and `inetOrgPerson` inherit requirements from their parent classes while allowing additional attributes suited for organizational and Internet user information, such as `uid` and `mail` in `inetOrgPerson`.

**MUST** means the entry must have a valid value for that attribute; **MAY** means it is allowed but not required. Allowed attributes are the combined result of all applicable object classes, including parent classes. The fact that an attribute is allowed by the schema **does not mean** the connected user has permission to read or modify it.

### Valid User Entry

LDIF (LDAP Data Interchange Format) example:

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

Explanation:

- **DN** places the entry under the `ou=people` branch, with RDN `uid=lan`.
- `objectClass` declares the appropriate class chain for a user.
- `cn` and `sn` satisfy the required attributes inherited from `person`.
- `uid` and `mail` fit the `inetOrgPerson` user model.

This example assumes the parent branch already exists and the server has loaded the corresponding schema. Specific object class definitions may differ across OpenLDAP, Active Directory, and other directory servers; always verify against the actual schema of the server you are using.

### Group Entry with Different Constraints

~~~ldif
dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: developers
member: uid=lan,ou=people,dc=example,dc=org
~~~

`groupOfNames` typically requires `cn` and at least one `member` value. Therefore, an empty group may be invalid for this class. If the business domain allows groups with no members, you should choose an object class model compatible with the schema/server rather than omitting a required attribute.

The `member` value is in DN format, but its schema alone does not by default guarantee that the referenced DN actually exists. Referential integrity, if needed, must be checked or enabled with appropriate support.

## 4. Attribute Type, Syntax, and Matching Rule

An object class answers **“which attributes can be used?”**; an attribute type definition answers **“what data does that attribute hold and how is it compared?”**.

An attribute type can describe:

- **Name and OID:** `cn` is the human-readable name; the OID identifies the definition in a standardized way.
- **Syntax:** whether the value is a string, number, DN, timestamp, or another data format per LDAP syntax.
- **Equality/substring/ordering matching rule:** how the server performs equality, substring, or ordering comparisons when that attribute type supports them.
- **SINGLE-VALUE:** if specified, an entry can have at most one value for that attribute; otherwise, the attribute can be multivalued depending on the definition.

For example, `member` of `groupOfNames` holds DNs; `cn` is usually a display-name string and can have multiple values. Exact comparison behavior must be based on the matching rules in the schema rather than inferred from the Java `String` type.

**Several important consequences:**

- The filter `(cn=tran thi lan)` may match case-insensitively if the attribute's matching rule and the server support it.
- Not every attribute type supports every comparison operation; substring search or ordering may not be applicable to certain attributes.
- Just because two values are both represented in Java as `String` does not mean LDAP compares them the same way.
- The schema validates syntax according to LDAP definitions; it generally does **not** replace business validation. For example, `mail` is allowed to hold a string matching the syntax, which does not mean the email address has been verified.

## 5. At What Stage Does the Server Validate the Schema?

The schema is typically enforced by the directory server when processing **Add** or **Modify** operations (and in rename-related scenarios). The client sends a request; the server checks object classes, attributes, and syntax before accepting the change.

~~~mermaid
flowchart TD
    A["Spring Data LDAP Application"] --> B["Add / Modify entry"]
    B --> C["Directory server"]
    C --> D{"Valid per schema and server rules?"}
    D -->|Yes| E["Proceed with permission checks and apply changes"]
    D -->|No| F["Return LDAP error code"]
~~~

**Scenario 1 — missing a MUST attribute**

~~~ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Tran Thi Lan
~~~

The entry is missing `sn`, even though it has `cn` and `uid`. A server that strictly enforces schema usually rejects creating the entry.

**Scenario 2 — attribute outside the object classes**

If an entry only has the `person` class and the application tries to write `mail`, the server may reject it because `mail` is not permitted by the applied set of object classes. You need to verify the appropriate class rather than arbitrarily adding unrelated object classes or disabling schema checking.

**Scenario 3 — undefined attribute**

If the application sends `favoriteColor` but the server does not have this attribute type, the operation may fail with `undefinedAttributeType`. Defining a new attribute type requires configuring the directory server's schema; it cannot be solved simply by adding a Java field.

| Common LDAP Result Code | Related Meaning | What to Check |
|---|---|---|
| `objectClassViolation (65)` | Missing a MUST attribute or using an inappropriate attribute/class | Check `objectClass`, inheritance, MUST/MAY |
| `undefinedAttributeType (17)` | Attribute type is unknown to the server | Check attribute name and server schema |
| `invalidAttributeSyntax (21)` | Value is invalid for the defined syntax | Check type, representation, and value content |
| `attributeOrValueExists (20)` | Adding a duplicate attribute/value per server rules | Check Modify operation and multivalued attributes |
| `invalidDNSyntax (34)` | Passed DN has invalid syntax | Check DN and escaping of RDN components |

Result codes are initial pointers; specific messages and troubleshooting steps depend on the directory server. Operation rejections can also stem from access permissions, password policies, naming rules, or other constraints not managed by the schema.

## 6. Direct Connection to Spring Data LDAP

In Java, an LDAP entity reflects a directory entry. **Java mapping annotations are not where the server schema is defined.** Declaring the entity properly helps the client construct and read attributes consistently, but the server remains the authority that decides whether an entry is valid.

Example of a user mapping entity:

~~~java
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

    // Default constructor and getters/setters as needed by the application.
}
~~~

Mapping to the schema:

| Java Component | LDAP Component | Meaning |
|---|---|---|
| `@Entry(objectClasses = ...)` | `objectClass` | Declares the class set used when mapping/writing the entry |
| `@Entry(base = "ou=people")` | Base branch | Selects the entity's base location in the DIT |
| `@Id Name dn` | Distinguished Name | Identifies the entry in the tree |
| `@Attribute(name = "cn")` | `cn` | Java field mapped to common name |
| `@Attribute(name = "sn")` | `sn` | Java field mapped to the required surname |
| `@Attribute(name = "mail")` | `mail` | Allowed attribute in the appropriate user class |

An entity that does not declare `sn` or leaves `sn` empty when adding an entry can cause `save(...)` to fail due to schema rules. Input data should be validated before writing, while still handling LDAP errors returned by the server. If you change `objectClasses` to another class, you must recheck all attributes used by the entity.

### Repository Queries Based on Schema Attributes

~~~java
import java.util.List;
import org.springframework.data.ldap.repository.LdapRepository;

public interface DirectoryPersonRepository
        extends LdapRepository<DirectoryPerson> {

    List<DirectoryPerson> findByUid(String uid);

    List<DirectoryPerson> findBySurname(String surname);
}
~~~

Here, derived method names are built from the **Java property names** (`uid` and `surname`); the `@Attribute(name = "sn")` annotation maps the `surname` field to the LDAP `sn` attribute. The repository must be configured with the appropriate context/base DN, and the server must support the queried attributes.

When you need to build an explicit filter, `LdapTemplate` and `LdapQueryBuilder` let you express conditions clearly:

~~~java
import java.util.List;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

public class DirectoryPersonFinder {
    private final LdapTemplate ldapTemplate;

    public DirectoryPersonFinder(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<DirectoryPerson> findByUid(String uid) {
        LdapQuery ldapQuery = query()
                .base("ou=people")
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(uid);

        return ldapTemplate.find(ldapQuery, DirectoryPerson.class);
    }
}
~~~

`uid` in this example is an attribute allowed by the schema. Use Spring LDAP's filter-building API to escape input values; avoid concatenating user strings directly into LDAP expressions like `"(uid=" + input + ")"` because it can cause filter errors or LDAP injection. Also, do not assume `uid` is unique across the entire tree unless the directory server enforces a dedicated constraint.

### How Does the Schema Affect CRUD?

| Operation | What to understand from the schema | What else to understand outside the schema |
|---|---|---|
| **Create** | Object classes, MUST/MAY attributes, syntax | Parent DN already exists, create permissions, valid RDN |
| **Read/Search** | Attribute names, matching rules, object classes | Base DN, scope, ACLs, search limits, and indexes |
| **Update** | Allowed attributes, value cardinality, syntax | Modify permissions and server policies |
| **Delete** | The schema itself rarely determines delete behavior | Delete permissions, child entries, referential relationships |
| **Rename/Move** | Naming/RDN attribute appropriate for the entry type | Target DN, rename/move permissions, and DIT rules |

**Common misconception example:** `@Attribute(name = "mail")` in Java cannot by itself make the server accept `mail` if the object class in use does not allow it. Adding an annotation only updates client-side mapping; the data contract still resides in the server schema.

## 7. How to Inspect the Schema Actually Enforced by the Server

Do not guess the schema solely from the directory product name. A server may have custom object classes and attribute types installed, or apply special rules to a specific branch.

Basic inspection workflow:

1. Connect to the target directory server with an account that has permission to read schema information.
2. Read the `subschemaSubentry` attribute if provided by the server to obtain the DN of the subschema entry.
3. At that DN, read `objectClasses` and `attributeTypes` to inspect the actual definitions.
4. Locate the object class used for your use case and follow `SUP` to aggregate inherited MUST/MAY attributes.
5. Cross-check attribute names, syntaxes, and matching rules against the Java entity and the filters used by the application.

Preliminary discovery command example (depending on server permissions and configuration):

~~~bash
ldapsearch -LLL -x \
  -H ldaps://ldap.example.org:636 \
  -s base -b "" subschemaSubentry
~~~

After obtaining the subschema DN from the result, run a base-scope query on that DN to read `objectClasses` and `attributeTypes`. **Do not** assume every directory uses the same schema DN, and avoid using unencrypted LDAP in production environments when transmitting sensitive information.

If you are using Active Directory, you may encounter a different class/attribute system and schema organization than the standard `inetOrgPerson` examples. If you use OpenLDAP or an embedded directory in tests, the loaded extensions also affect entry acceptance.

## 8. Schema-Driven Design and Testing

A practical workflow when building an “employee management” feature with Spring Data LDAP:

1. **Identify the entry type:** choose `inetOrgPerson` if it fits the business requirements and is supported by the server; do not pick a class merely because its name resembles a Java object.
2. **Map out the data table:** separate required `cn`/`sn` from optional `mail`/`telephoneNumber`; check which attributes are multivalued.
3. **Choose the DN and base:** for example `uid=<value>,ou=people,dc=example,dc=org`, verify naming rules, and safely escape RDN values using a DN builder API.
4. **Map the entity:** use `@Entry`, `@Id`, and `@Attribute` according to the verified object classes and attribute types.
5. **Validate data before writing:** reject missing `sn`, values incompatible with syntax, or attributes outside the object class scope.
6. **Test against a real directory or a test directory with an equivalent schema:** execute Add, Modify, Search, and Rename, and inspect actual server error codes.

Include meaningful test cases:

| Scenario | Expected Result |
|---|---|
| Add `inetOrgPerson` with `cn`, `sn`, `uid` present | Succeeds if DN, permissions, and other constraints are valid |
| Missing `sn` | Rejected due to required attribute constraint |
| Write an attribute type undefined on the server | Rejected with an error related to undefined attribute |
| Query `uid` with special characters in input | Filter is still escaped and executes properly |
| Change RDN containing commas, equals signs, or escapable characters | DN is built validly without mis-splitting components |
| Read/modify using a restricted-permission account | Behavior follows ACLs, independent of whether attributes are schema-valid |

An embedded directory or LDAP container is very helpful for integration tests, but it must load the appropriate schema and should not be assumed to behave identically to the production server. When testing schema errors, verify that the test server has **schema checking enabled**.

## 9. Common Misconceptions

- **“Having a Java field means LDAP will store it.”** False. The server must know that attribute type, and the entry's object classes must allow it.
- **“Having `uid` guarantees every user is unique.”** False. RDNs only need to be distinct within the same parent DN; `uid` uniqueness across branches is a separate constraint.
- **“Schema allowing `userPassword` means passwords are stored securely.”** False. Credential protection depends on password storage/matching mechanisms, policies, and transport security.
- **“Adding `@Entry` creates the object class on the server.”** False. Annotations describe how the entity maps; installing or modifying schemas is directory configuration work.
- **“If an attribute is valid, every account can read/write it.”** False. ACLs and access policies are checked separately.
- **“Having a `member` value means the member entry definitely exists.”** False. DN syntax does not imply referential integrity.

## 10. Takeaways and References

**The schema defines valid entry structure; DIT and DN define entry location; Spring Data LDAP maps data and sends operations; the directory server validates and decides whether to accept the request.**

When encountering Add/Modify errors, inspect `objectClass`, inherited MUST/MAY fields, attribute syntax, DN/RDN, and then server permissions and policies in that order. This layered analysis prevents mistakenly editing Java mappings when the real cause lies in the LDAP schema.

Foundational standards for reference:

- [RFC 4512 — LDAP: Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512): object classes, attribute types, schema, and DIT models.
- [RFC 4517 — LDAP: Syntaxes and Matching Rules](https://www.rfc-editor.org/rfc/rfc4517): syntaxes and matching rules.
- [RFC 4519 — LDAP: Schema for User Applications](https://www.rfc-editor.org/rfc/rfc4519): examples of `person`, `organizationalPerson`, `groupOfNames`, and common attributes.
- [RFC 2798 — Definition of the inetOrgPerson LDAP Object Class](https://www.rfc-editor.org/rfc/rfc2798): the `inetOrgPerson` class.
