# Modeling Users with person, organizationalPerson, and inetOrgPerson

In an LDAP directory, a user is represented by an **entry** in the Directory Information Tree (DIT), having a **Distinguished Name (DN)**, attributes, and an `objectClass` set that defines its valid structure. The three common object classes for modeling people are `person`, `organizationalPerson`, and `inetOrgPerson`. They have an **inheritance relationship**, so choosing a class directly affects which attributes are required or allowed, how entries are searched, and how entries are mapped to Java objects using Spring Data LDAP.

This lesson belongs to the **Users and Groups** chapter of `SPRING_DATA_LDAP`. The focus is on designing schema-compliant user entries, distinguishing between object classes, and connecting that model with repositories, `LdapTemplate`, CRUD operations, DN management, filters, secure connections, and testing against an LDAP directory.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain the difference between an entry, DN, RDN, attribute, object class, and LDAP schema.
- Describe the inheritance chain `top → person → organizationalPerson → inetOrgPerson` and identify which attributes are always required.
- Choose `person`, `organizationalPerson`, or `inetOrgPerson` based on the business data to be stored.
- Create valid user entries in LDIF format; distinguish `uid`, `cn`, and DN.
- Map entries using `@Entry`, `@Id`, and `@Attribute`, and query users via a Spring Data LDAP repository or `LdapTemplate`.
- Identify schema violations, invalid DNs, duplicate identifiers, password exposure, and LDAP filter injection.

## 2. How Do Entry, DN, objectClass, and Schema Relate?

Imagine a directory with the following structure:

~~~text
dc=example,dc=org
├── ou=people
│   ├── cn=Pham Van An
│   ├── cn=Tran Thi Mai
│   └── uid=lan
└── ou=groups
    └── cn=engineering
~~~

Each line under `ou=people` corresponds to an **entry**. An entry has:

| Component | Meaning | Example |
| --- | --- | --- |
| DN | Distinguished name of the entry across the entire tree. | `uid=lan,ou=people,dc=example,dc=org` |
| RDN | Name component of the entry under its current parent. | `uid=lan` |
| Attribute | A pair of attribute name and one or more values. | `cn: Nguyen Thi Lan`, `mail: lan@example.org` |
| `objectClass` | Declares the entry type and which attributes are allowed/required. | `inetOrgPerson` |
| LDAP schema | Rules validating object classes, data types, and attributes. | `person` requires `cn` and `sn` |

**The DN is the address of the entry**, whereas `uid` or `mail` are attributes inside the entry. Do not assume `uid` is always the RDN: an `inetOrgPerson` entry can use `cn=...` as its RDN while still having `uid`. Conversely, when using `uid=lan` as the RDN, the `uid` attribute must have a value matching the RDN according to LDAP naming rules.

The schema also defines the kinds of object classes:

- **STRUCTURAL:** Defines the structural nature of the entry; classes in the same inheritance chain can appear together in `objectClass`.
- **AUXILIARY:** Adds extra attributes through mechanisms permitted by the server's schema.
- **ABSTRACT:** Serves as a base/framework for other object classes; for example, `top`.

`person`, `organizationalPerson`, and `inetOrgPerson` are all **STRUCTURAL** and lie on the same inheritance chain. They are **not** three independent types to be attached arbitrarily to an entry.

## 3. The person → organizationalPerson → inetOrgPerson Inheritance Tree

~~~mermaid
flowchart TD
    A["top (ABSTRACT)"] --> B["person (STRUCTURAL)"]
    B --> C["organizationalPerson (STRUCTURAL)"]
    C --> D["inetOrgPerson (STRUCTURAL)"]
    B -.-> E["Required: cn, sn"]
    C -.-> F["Adds work / organizational info"]
    D -.-> G["Adds uid, mail, displayName, ..."]
~~~

Every subclass **inherits** the required (`MUST`) and allowed (`MAY`) attributes of its parent class.

| Object class | Purpose | `MUST` attributes | Notable `MAY` attribute examples |
| --- | --- | --- | --- |
| `person` | Minimal information about an individual. | `cn`, `sn` | `description`, `telephoneNumber`, `userPassword`, `seeAlso` |
| `organizationalPerson` | Individual within an organization, with job title/unit info. | Inherits `cn`, `sn`; adds no new `MUST`. | `title`, `ou`, `l`, `postalAddress`, `postalCode` |
| `inetOrgPerson` | User with rich attributes suited for networked and enterprise applications. | Inherits `cn`, `sn`; adds no new `MUST`. | `uid`, `mail`, `givenName`, `displayName`, `employeeNumber`, `mobile` |

The `MAY` column lists only **representative examples**, not the entire schema; directories may also implement vendor-specific object classes and extended attributes. Check the actual server schema when adding specialized attributes.

### 3.1. person: Minimal Model

`person` is appropriate when you only need to know an individual's name and surname:

~~~ldif
dn: cn=Pham Van An,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
cn: Pham Van An
sn: Pham
description: External contact
~~~

Key points to note:

- `cn` (*common name*) and `sn` (*surname*) are **required**. If either is missing, the server may return an `objectClassViolation` error.
- `cn` is not necessarily a stable login identifier. Display names can change and can be duplicated across multiple people.
- `userPassword` is in the set of attributes that `person` allows, but **being allowed to store it does not mean you should**. How passwords are stored, accessed, and verified depends on server configuration and security policies.

### 3.2. organizationalPerson: Adding Organizational Context

`organizationalPerson` inherits from `person` and allows storing additional attributes related to job position, such as `title` and `ou`:

~~~ldif
dn: cn=Tran Thi Mai,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
cn: Tran Thi Mai
sn: Tran
title: QA Engineer
ou: Quality Assurance
telephoneNumber: +84 28 5555 0101
~~~

`organizationalPerson` does not require `title` or `ou`. The entry in this example still needs `cn` and `sn` because they are **inherited** from `person`.

### 3.3. inetOrgPerson: User Model Commonly Used in Applications

`inetOrgPerson` inherits from `organizationalPerson` and adds many common attributes such as `uid`, `mail`, `givenName`, `displayName`, and `employeeNumber`. This is usually the most convenient choice for user accounts in enterprise LDAP applications.

~~~ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Nguyen Thi Lan
sn: Nguyen
givenName: Lan
displayName: Nguyen Thi Lan
mail: lan@example.org
title: Backend Developer
ou: Engineering
~~~

Here:

- `uid=lan` is the **RDN**; the entire string `uid=lan,ou=people,dc=example,dc=org` is the **DN**.
- `cn` and `sn` remain required even though `inetOrgPerson` does not declare any additional `MUST` attributes itself.
- `uid` and `mail` are allowed attributes, **not required** merely because `inetOrgPerson` is used.
- Optional attributes are not automatically guaranteed to be unique across the entire directory. Identifier and uniqueness enforcement policies depend on the application, data, and server configuration.

**Why does LDIF list all four `objectClass` values?** Writing `top` and the full parent chain keeps the entry readable, consistent with the schema model, and aligned with how many directories represent an entry's class hierarchy. When using Spring LDAP ODM, mapping metadata can declare the required classes; verify the resulting created entry on the actual server.

## 4. Which Object Class Should You Choose?

| Requirement | Commonly suitable choice | Reason |
| --- | --- | --- |
| Store a minimal contact with name/surname | `person` | Few business attributes while remaining schema-compliant. |
| Store an HR profile with department/title | `organizationalPerson` | Provides organizational attributes such as `ou` and `title`. |
| Store an application user with `uid`, email, and work details | `inetOrgPerson` | Provides common user attributes and inherits organizational classes. |
| Store groups and members | A group object class, e.g. `groupOfNames` | A group is a different kind of entry, not a subclass of `person`. |

Do not "upgrade" all entries to `inetOrgPerson` if they represent entities other than people; nor should you attach unrelated **STRUCTURAL** classes outside the inheritance chain just to gain an extra attribute. If schema extensions are needed, use classes/attributes supported by the directory and follow STRUCTURAL/AUXILIARY rules properly.

## 5. Relationship Between Users and Groups

The "Users and Groups" topic requires distinguishing user entries from group entries. `inetOrgPerson` describes **people**, whereas groups can use `groupOfNames`, in which `member` points to the **DN of each member**:

~~~ldif
dn: cn=engineering,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: engineering
member: uid=lan,ou=people,dc=example,dc=org
member: cn=Tran Thi Mai,ou=people,dc=example,dc=org
~~~

In the standard schema, `groupOfNames` requires `cn` and at least one `member`. Because members are referenced by DN, **changing a user's DN** can affect group memberships depending on whether the server automatically updates references.

Do not assume a user entry always has a `memberOf` attribute. This attribute is typically a computed attribute or a directory-specific extension. When checking group membership, understand the server's schema/capabilities and consider querying groups by `member=<DN>`.

## 6. Mapping inetOrgPerson to Java with Spring Data LDAP

With Spring Data LDAP, the entity model connects LDAP data with Java objects. You can declare:

- `@Entry`: Java class mapped to an LDAP entry, specifying `base` and `objectClasses`.
- `@Id`: field holding the entry's DN, typically typed as `javax.naming.Name`.
- `@Attribute`: maps an LDAP attribute to a Java field.
- `LdapRepository`: performs read/write operations following the repository model.

### 6.1. Entity for a User Entry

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

    @Attribute(name = "givenName")
    private String givenName;

    @Attribute(name = "mail")
    private String email;

    public Name getDn() { return dn; }
    public void setDn(Name dn) { this.dn = dn; }

    public String getUid() { return uid; }
    public void setUid(String uid) { this.uid = uid; }

    public String getCommonName() { return commonName; }
    public void setCommonName(String commonName) { this.commonName = commonName; }

    public String getSurname() { return surname; }
    public void setSurname(String surname) { this.surname = surname; }

    public String getGivenName() { return givenName; }
    public void setGivenName(String givenName) { this.givenName = givenName; }

    public String getEmail() { return email; }
    public void setEmail(String email) { this.email = email; }
}
~~~

The example above uses **Spring LDAP ODM annotations**, which are part of the Spring Data LDAP ecosystem. `@Id` does not represent a primary key column in a relational database: it represents the distinguished name of the **entry** in LDAP.

If the server allows an attribute to have multiple values (`cn`, `mail`, etc.), mapping it to a single `String` is only appropriate when **business conventions guarantee a single value**. If multiple values must be preserved, choose a collection type and test mapping behavior with your version of Spring LDAP.

### 6.2. Repository for Finding Users

~~~java
import java.util.List;
import java.util.Optional;

import org.springframework.data.ldap.repository.LdapRepository;

public interface DirectoryPersonRepository
        extends LdapRepository<DirectoryPerson> {

    Optional<DirectoryPerson> findByUid(String uid);

    List<DirectoryPerson> findBySurname(String surname);
}
~~~

Assumed connection configuration:

~~~yaml
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: cn=svc-reader,ou=service,dc=example,dc=org
    password: YOUR_SECRET_FROM_ENV
~~~

Here `@Entry(base = "ou=people")` describes the entry branch relative to the configured base, while `spring.ldap.base` specifies the directory root for the context. Exact details of relative vs. full DN representation may depend on how the application constructs entities and configures `ContextSource`; test reading, creating, and renaming DNs against your target directory.

The `findByUid` method is derived from the method name based on the entity's `uid` field. However, `Optional` assumes **at most one** result; if the directory data contains multiple entries sharing the same `uid`, consistency constraints and appropriate error handling are required.

### 6.3. Explicit Queries with LdapTemplate

If you need control over search scope and filters:

~~~java
import java.util.List;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;

public class DirectoryLookup {
    private final LdapTemplate ldapTemplate;

    public DirectoryLookup(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findCommonNamesByUid(String uid) {
        if (uid == null || uid.isBlank()) {
            return List.of();
        }

        LdapQuery query = LdapQueryBuilder.query()
                .base("ou=people")
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(uid);

        return ldapTemplate.search(
                query,
                (AttributesMapper<String>) attrs ->
                        (String) attrs.get("cn").get()
        );
    }
}
~~~

`LdapQueryBuilder` builds filters from attribute names and **escaped input values** using the library's escaping mechanism, which is safer than string concatenation like `"(uid=" + uid + ")"`. If you also need to handle access permissions, result counts, or multi-valued attributes, you can choose specialized mappers and query strategies.

Do not confuse **LDAP filter escaping** with **DN escaping**: they follow different rules. For DNs built from user input, use DN-building APIs such as `LdapNameBuilder` or `LdapName` rather than concatenating DN strings manually.

## 7. Creating and Updating Entries According to Schema

An application must clearly define identifiers, required attributes, and renaming policies before performing CRUD operations.

### 7.1. Before Creating (Create)

Suppose you want to add a user with `uid=linh`:

1. Validate `uid` against enterprise identifier rules; do not allow empty values.
2. Prepare a valid DN, for example `uid=linh,ou=people,dc=example,dc=org`.
3. Assign the appropriate `objectClass` chain for `inetOrgPerson`.
4. Provide both `cn` and `sn`, along with the `uid` used as the RDN.
5. If needed, set `mail`, `givenName`, and `title`; do not force every optional attribute to be present.
6. Save the entry using a repository/`LdapTemplate` with an account authorized to create entries under that branch.
7. Verify that exactly one entry carries the identifier according to business conventions.

**Race condition note:** Querying "does not exist yet" before creation does not by itself solve two concurrent requests trying to create the same entry. Directories generally block **duplicate DNs**, but that does not automatically guarantee `uid` uniqueness across branches or under different DNs.

### 7.2. When Updating (Update)

You can modify `mail`, `title`, and `telephoneNumber` within schema and ACL limits. Before saving, preserve `cn`, `sn`, and the appropriate object class set.

Do not turn `cn` or `uid` into an "immutable key" simply because it was used in the DN. If you modify an attribute that serves as the RDN, you may need **Modify DN / Rename** instead of merely updating the attribute. Changing a DN can affect groups, references, and external systems that store the old DN.

### 7.3. When Deleting (Delete)

Deleting an entry operates on the DN and depends on ACL permissions. Before deleting, determine the policy for handling group references, applications that stored the DN, and audit logging requirements. LDAP does not inherently cascade changes like foreign keys in a relational database.

## 8. Security When Storing and Querying Users

User entries often contain personal data and sometimes attributes that support authentication. Apply these principles:

- Use **LDAPS** or **StartTLS established successfully before Bind**; verify certificates and hostnames.
- Use a service account with the minimum privileges needed, especially when searching users or reading groups; never assume this account should have write access to every entry.
- Do not map or return `userPassword` as ordinary profile data. Never store plaintext passwords or print passwords in logs; password storage and verification mechanisms are managed by the directory.
- Read only the attributes needed for business logic; enforce read permissions for `mail`, phone numbers, and HR info according to policy.
- Use filter builders/escaping APIs to handle input; check for multiple returned entries instead of silently picking the first record.
- Authenticate users with a proper Bind instead of treating "DN found" as a successful login. Empty passwords must be rejected at the application layer.

Distinguish **authentication** (a Bind proving login credentials) from **authorization** (LDAP ACLs and application policies). `inetOrgPerson` describes profile structure; it **does not grant permissions**, generate passwords, or ensure an account is allowed to sign in.

## 9. Common Mistakes

| Design or operational mistake | Symptom/consequence | Fix |
| --- | --- | --- |
| `person` entry missing `sn` | Rejected by schema, often with `objectClassViolation`. | Provide both `cn` and `sn`. |
| Setting `mail` on an entry declaring only `person` | Server may reject the disallowed attribute. | Choose an object class supporting `mail`, such as `inetOrgPerson`. |
| Attaching two independent structural classes | Violates structural object class rules. | Use only a valid inheritance chain; consider an appropriate auxiliary class. |
| Assuming `uid` is unique by default | Two entries with different DNs can share the same `uid`. | Define uniqueness scope and configure/enforce constraints. |
| Treating `cn` as username | Person names can collide or change. | Establish a separate stable identifier (`uid` or business ID). |
| Editing the RDN like a normal attribute | DN and references may fall out of sync with expectations. | Use a Rename/Modify DN operation and review references. |
| Concatenating strings to build LDAP filters | Special characters can alter filter semantics. | Use `LdapQueryBuilder` or standard filter escaping. |
| Mapping a multi-valued attribute to a single string without conventions | Data loss or inaccurate updates. | Design an appropriate data type and test it. |
| Assuming `memberOf` always exists | Fails to find groups on other directories. | Query groups according to the verified schema. |

## 10. Hands-on Directory Testing Exercise

Prepare an LDAP test server (for example OpenLDAP or an embedded LDAP directory supported by your Spring environment), enable the schema, and create the `ou=people` and `ou=groups` branches. Do not use real passwords or real personal information.

You can inspect an entry after creation using `ldapsearch` (depending on your environment), entering the password securely via `-W`:

~~~bash
ldapsearch -x \
  -H ldaps://ldap.example.org:636 \
  -D "cn=svc-reader,ou=service,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" \
  "(uid=lan)" dn objectClass cn sn uid mail title
~~~

This command demonstrates finding an entry and retrieving the required attributes. The test LDAP server must configure TLS and a valid trusted certificate.

### Test Case Matrix

| Test case | Expected result |
| --- | --- |
| Create `person` with `cn` and `sn` | Valid entry, can be read back. |
| Create `person` missing `sn` | Server rejects due to schema violation. |
| Create `organizationalPerson` with `title` and `ou` | Extended attributes are stored/read while keeping `cn` and `sn`. |
| Create `inetOrgPerson` with `uid` and `mail` | Query by `uid` finds the right entry and Java fields map properly. |
| Create entry with only `person` containing `mail` | A schema-enforcing server rejects it if no other object class allows `mail`. |
| Search `uid` containing LDAP filter special characters | Filter structure is not altered; no unintended entries are returned. |
| Add two entries with different DNs but duplicate `uid` | Verify whether the application/directory enforces uniqueness; do not assume the schema blocks it automatically. |
| Change the DN of a user who is in a group | Verify whether `member` is updated according to server/application policy. |
| Read `mail` with an unauthorized account | ACL denies access or hides the attribute according to policy. |

At the Spring Data LDAP level, write integration tests for repositories and `LdapTemplate` against a real/embedded directory, load LDIF fixtures, and **clean up data after testing**. Verify data read back from the directory after create, update, DN rename, and delete operations rather than only checking Java objects before saving.

## 11. Self-Review Questions

1. Which classes does `inetOrgPerson` inherit from, and why must an `inetOrgPerson` entry still have `cn` and `sn`?
2. How does `uid` differ from DN? Why can two entries with different DNs still have the same `uid`?
3. If you need `mail` and `displayName`, how does choosing between `person` and `inetOrgPerson` differ?
4. If a user changes a username currently used as their RDN, what LDAP operation should be considered?
5. Why might mapping `mail` to `String` not be suitable for every directory?
6. How do `memberOf` and `member` differ in group modeling?
7. Why is finding an `inetOrgPerson` entry not sufficient to conclude that a user has logged in successfully?

**Key takeaway:** `person` lays the foundation with `cn` and `sn`; `organizationalPerson` adds organizational attributes; `inetOrgPerson` adds common user attributes such as `uid` and `mail`. All three lie on one structural inheritance chain. In Spring Data LDAP, map **strictly according to schema**, manage **DNs explicitly**, query with **safe filters**, and test against a realistically configured directory.

### References

- [RFC 4512 — LDAP: Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512): entry model, schema, and object class relationships.
- [RFC 4519 — LDAP: Schema for User Applications](https://www.rfc-editor.org/rfc/rfc4519): definitions of `person`, `organizationalPerson`, `groupOfNames`, and standard attributes.
- [RFC 2798 — Definition of the inetOrgPerson LDAP Object Class](https://www.rfc-editor.org/rfc/rfc2798): definition of `inetOrgPerson` and extended attributes.
- [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/): repositories and LDAP mapping conventions.
- [Spring LDAP Reference](https://docs.spring.io/spring-ldap/reference/): `LdapTemplate`, ODM annotations, context, connections, and queries.
