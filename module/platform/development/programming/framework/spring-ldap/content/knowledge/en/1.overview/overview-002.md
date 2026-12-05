# How Directory Service, Entry, Attribute, and Object Class Relate

In Spring LDAP, applications commonly look up users, groups, or organizational units through an LDAP server. To understand a search query or an operation that adds or updates an object using `LdapTemplate`, `LdapClient`, or ODM, you first need to distinguish four concepts: a **directory service** is the system that provides directory data; an **entry** is an object in the directory; an **attribute** holds the data of that object; and an **object class** defines which attributes an entry is allowed or required to carry.

This lesson belongs to the **Big Picture** section of Spring LDAP and focuses on the data model. The examples use a hypothetical directory tree under the `dc=example,dc=org` domain to connect LDAP concepts to how entries are read, searched, and mapped in a Java application.

## 1. Big Picture: From Directory Service to Individual Attributes

A **directory service** stores and serves information about objects such as accounts, groups, departments, devices, or services. It typically serves lookup, identity, and administrative tasks. LDAP (*Lightweight Directory Access Protocol*) is the protocol clients use to communicate with the directory service: connecting, authenticating (*bind*), searching (*search*), reading, and modifying entries.

Data is usually organized into a **Directory Information Tree (DIT)**: each node is an entry, and nodes have parent–child relationships defined by a **Distinguished Name (DN)**. For example:

~~~text
dc=example,dc=org
├── ou=people
│   ├── uid=an
│   └── uid=binh
└── ou=groups
    └── cn=developers
~~~

In this tree, the full path of An's account is `uid=an,ou=people,dc=example,dc=org`. The segments `uid=an`, `ou=people`, `dc=example`, and `dc=org` are **Relative Distinguished Names (RDNs)** at each level. A DN distinguishes one entry from all other entries in the tree; `uid=an` on its own only identifies a relative name within the scope of its parent entry.

| Concept | Question the Concept Answers | Example |
|---|---|---|
| **Directory service** | Where does the data live, and what protocol do clients use to query and modify it? | An LDAP server serving the `dc=example,dc=org` domain |
| **Entry** | Which specific object is stored in the tree? | Account `uid=an,ou=people,dc=example,dc=org` |
| **Attribute** | What information does that object have? | `cn`, `sn`, `uid`, `mail` |
| **Object class** | Which attributes must or may the entry have according to the schema? | `inetOrgPerson`, `organizationalUnit`, `groupOfNames` |

The core relationship is: **a directory service contains a tree of entries; each entry has a DN and a set of attributes; among those attributes, `objectClass` declares the schema classes that govern the entry's structure.**

## 2. Entry: An Object with an Identity in the Tree

Each entry consists of:

- **DN**: the full distinguished name, identifying the entry's position and name in the DIT.
- **Attributes**: a set of attribute type and one-or-more-value pairs, such as `cn: Nguyen Van An`.
- **`objectClass`**: a special attribute listing one or more object classes of the entry, governed by the server's schema.

A common format for exchanging or loading LDAP data is **LDIF (LDAP Data Interchange Format)**. Example of a user entry:

~~~ldif
dn: uid=an,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an
cn: Nguyen Van An
sn: Nguyen
givenName: Van An
mail: an@example.org
~~~

Reading the example from top to bottom: the DN shows this is an entry with relative name `uid=an` located under `ou=people`; the `objectClass` lines indicate the entry represents a person according to the schema; `uid`, `cn`, `sn`, `givenName`, and `mail` carry the actual data.

> The LDIF here is illustrative data, not a creation command. To load it successfully, the parent entry must already exist, the server's schema and naming policies must accept the structure, and the acting account must have sufficient permissions.

**A DN is not synonymous with a single attribute.** A DN is the sequence of RDNs from the entry up to the relevant root; the `uid` attribute in the example holds the value `an` used as the RDN at the user level. Two people with the same `cn` can still be two distinct entries if their DNs differ. Conversely, entries under the same parent cannot share the same DN.

When renaming or moving an entry to another branch, the entry's DN changes and the DNs of child entries may be affected. Therefore, applications should not treat a DN as an immutable key, nor should they assume `cn` or `mail` are always unique.

## 3. Attribute: Type, Values, and Rules

An **attribute type** defines the name and characteristics of an attribute, such as `cn` (common name), `sn` (surname), `mail` (email address), or `member` (DN of a group member). An **attribute value** is a concrete value associated with that attribute type.

~~~text
entry: uid=an,ou=people,dc=example,dc=org
  ├── uid         → "an"
  ├── cn          → "Nguyen Van An"
  ├── sn          → "Nguyen"
  ├── mail        → "an@example.org"
  └── objectClass → "top", "person",
                    "organizationalPerson", "inetOrgPerson"
~~~

An attribute can be **multi-valued** if the schema definition permits it. For example, `member` in a group entry typically lists multiple DNs; `objectClass` also commonly has multiple values. You should not design Java models assuming every attribute is always a single string.

The schema can specify the attribute's *syntax* and *matching rules*. Therefore, comparison, case normalization, value validation, and searching depend on the concrete definitions on the server; you cannot assume every attribute behaves like an ordinary Java string.

Beyond regular data attributes typically declared by applications, a server may manage **operational attributes** such as `createTimestamp`, `modifyTimestamp`, or vendor-specific technical identifiers. These attributes may have to be explicitly requested during searches, and support varies across products. Similarly, `memberOf` may be a server-computed attribute depending on configuration; not all LDAP servers provide it.

## 4. Object Class: Structural Contract of an Entry

An **object class** is a definition in the **schema** specifying which attributes an object type must have and which attributes it is allowed to have.

- **MUST**: required attributes for an entry of that class (including inherited requirements).
- **MAY**: attributes allowed to appear, though not required.
- **SUP**: parent class from which the object class inherits.

For example, the `person` class requires `cn` and `sn`. The `organizationalPerson` class inherits from `person`; `inetOrgPerson` in turn inherits from `organizationalPerson` and adds many attributes for employee/account profiles such as `mail`, `givenName`, or `uid` (depending on the class and inheritance rules). Consequently, the `inetOrgPerson` entry above must still satisfy the `cn` and `sn` requirements from its ancestor class `person`.

~~~text
top                       [abstract]
 └── person                [structural; MUST: cn, sn]
      └── organizationalPerson
           └── inetOrgPerson
~~~

LDAP schemas categorize object classes by role:

| Kind | Role | How to Understand It |
|---|---|---|
| **STRUCTURAL** | Defines the structural essence of the entry | For example, `person` → `organizationalPerson` → `inetOrgPerson` form a single structural inheritance chain |
| **AUXILIARY** | Adds capabilities/attributes to an entry when permitted by schema and server | Does not replace the primary structural class |
| **ABSTRACT** | Base class for other classes to inherit from | For example, `top` |

An entry typically has **one valid structural object class chain**, optionally accompanied by auxiliary classes. Declaring multiple classes does not mean you can arbitrarily mix unrelated structural classes. The server validates the schema when adding or modifying an entry; the exact list of classes and detailed constraints depend on the deployed schema.

Common pitfall: **an object class is neither an entry nor a table in a relational database**. An object class is a template/constraint. Two entries of the same `inetOrgPerson` class may have different optional attributes, yet both must satisfy the shared schema requirements.

### Three Entries with Three Different Roles

Suppose the root branch `dc=example,dc=org` already exists. You can picture an LDIF dataset as follows:

~~~ldif
dn: ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people
description: Accounts used by applications

dn: ou=groups,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: groups

dn: uid=an,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an
cn: Nguyen Van An
sn: Nguyen
mail: an@example.org

dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: developers
member: uid=an,ou=people,dc=example,dc=org
~~~

- **`organizationalUnit`** is used for organizational branch entries like `ou=people`; the `ou` attribute is required by this class definition.
- **`inetOrgPerson`** represents a person; in the example, `cn` and `sn` are required by the ancestor class `person`.
- **`groupOfNames`** represents a group; `cn` and `member` are required attributes. `member` holds member DNs and can have multiple values when the group has multiple people.

Group entries sit under `ou=groups`, while user entries sit under `ou=people`. **Membership** is expressed by `member` values referencing DNs, not by parent–child hierarchy in the DIT. A standard schema validates the data type; whether referenced entries must exist, are automatically updated when a DN changes, or are enforced like foreign keys depends on the server's features and configuration.

## 5. How DN, RDN, Schema, and Object Class Work Together on Writes

When an application creates the entry `uid=an,ou=people,dc=example,dc=org`, you can picture the server evaluating the following questions in sequence:

1. **Location**: Is `ou=people,dc=example,dc=org` a valid parent entry that already exists?
2. **Name**: Is the DN valid, free of conflicts with other entries, and does the RDN `uid=an` comply with naming policies?
3. **Structure**: Does the `objectClass` set form a class combination accepted by the schema?
4. **Attributes**: Are required attributes such as `cn` and `sn` present, and are the remaining attributes permitted with valid syntax?
5. **Access rights**: Does the bound identity have permission to add an entry at that location?

An `inetOrgPerson` entry missing `sn` can be rejected for violating the object class. An entry with a valid schema can still be rejected if write permission is missing or the parent DN does not exist. **Schema controls the structural validity of data; LDAP permissions/ACLs control who can read and write** — these are two separate layers of control.

For subsequent operations, modifying `mail` is an **attribute modification**; changing `uid=an` to `uid=an.nguyen` is a **DN rename/move** according to server capabilities. Adding or removing `member` values updates the group entry's contents. In Spring LDAP, these operations are represented by entry-manipulation APIs; choose the right API based on whether you are modifying attributes or changing the DN.

## 6. Searching: Going from DN to a Matching Set of Entries

An LDAP client searches by specifying a **search base**, **search scope**, **filter**, and list of attributes to retrieve.

Example request: "Find the person with `uid=an` under the `ou=people` branch and retrieve only full name, surname, and email".

~~~text
Search base : ou=people,dc=example,dc=org
Scope       : subtree
Filter      : (&(objectClass=inetOrgPerson)(uid=an))
Attributes  : cn, sn, mail
~~~

The filter here uses two **entry attributes**: `objectClass` and `uid`. It finds entries that both have the appropriate object class and have `uid` equal to `an`. There is no "search directly inside a class" like querying a SQL table. The search base limits the portion of the tree traversed; the filter limits which entries match the condition.

| Search scope | Scope |
|---|---|
| **OBJECT / base** | Only the entry at the search base |
| **ONELEVEL / one** | Direct child entries of the search base |
| **SUBTREE / sub** | The search base and all levels beneath it |

For example, when the base is `ou=people,dc=example,dc=org`, a `SUBTREE` search can retrieve `uid=an`; an `OBJECT` search at that base inspects only the `ou=people` entry itself. Actual results are also subject to read permissions and server limits.

### Connecting to Spring LDAP

After the application configures a `ContextSource` to connect, bind, and set the base DN `dc=example,dc=org`, it can use `LdapTemplate` with `LdapQueryBuilder` to search. Illustrative Java example:

~~~java
import java.util.List;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

record DirectoryPerson(String cn, String mail) {}

public class PersonDirectory {
    private final LdapTemplate ldapTemplate;

    public PersonDirectory(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<DirectoryPerson> findByUid(String uid) {
        LdapQuery ldapQuery = query()
                .base("ou=people")
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(uid);

        return ldapTemplate.search(
                ldapQuery,
                (AttributesMapper<DirectoryPerson>) attrs -> {
                    String cn = (String) attrs.get("cn").get();
                    String mail = attrs.get("mail") == null
                            ? null
                            : (String) attrs.get("mail").get();
                    return new DirectoryPerson(cn, mail);
                }
        );
    }
}
~~~

In this example:

- `ContextSource` (configured elsewhere) manages connection details and the mechanism for obtaining an LDAP context; the base DN is assumed to be `dc=example,dc=org`.
- `.base("ou=people")` sets the search branch **relative** to the `ContextSource`'s base DN.
- `.where("objectClass").is("inetOrgPerson").and("uid").is(uid)` expresses conditions on attributes; the filter builder API handles special characters in values far more safely than manual string concatenation.
- `AttributesMapper` converts returned attributes into a Java DTO. The example extracts the first value of `cn`, treats `mail` as optional, and does not yet handle multi-valued attributes.
- If you also need the **DN** of the resulting entry, use a context-aware mapping API (such as `ContextMapper`) instead of `AttributesMapper` alone.

The same entry/attribute/schema model can be operated on with the fluent `LdapClient`, or mapped to objects via **ODM** using annotations such as `@Entry`, `@Id`, and `@Attribute`. The APIs differ in Java style; they still send LDAP requests to the server and remain subject to the same DN, schema, and permission constraints.

**Security note:** this example only illustrates the query part. In production systems, use proper TLS (LDAPS or StartTLS), a least-privilege bind account, externalized secret management, and limits on returned attributes and search scope. Never concatenate user input directly into `(&(uid=...))` expressions, because special characters can alter the filter's meaning; use the builder or LDAP filter escaping. Finding an entry that matches a filter does not mean the user is authenticated or authorized in the application.

## 7. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| "`inetOrgPerson` is a user record." | That is an object class; `uid=an,...` is the actual entry. |
| "`cn` is the DN." | `cn` is an attribute; the DN is the full RDN sequence identifying the entry's position. |
| "`objectClass` only has one value." | An entry usually declares multiple classes along an inheritance chain and may also have auxiliary classes. |
| "Any entry with the `person` class must have `mail`." | `person` requires `cn` and `sn`; `mail` is not a required attribute of `person`. |
| "A user is in a group because the group is the user's parent in the tree." | Group membership is typically represented by `member`/DN attributes or a server-specific group mechanism. |
| "`memberOf` exists on every LDAP server." | Some servers generate this attribute from their group mechanism; do not assume it is always present. |
| "A valid schema means you can add or modify an entry." | It also depends on the parent entry, DN, ACLs, server policies, and connection state. |
| "Searching by `uid` authenticates the user." | Search only retrieves information. Authentication requires an appropriate bind/credential verification flow. |

## 8. Self-Check with a Scenario

**Scenario.** The operations team needs to store the account `uid=linh,ou=people,dc=example,dc=org` with the name "Tran Mai Linh" and add her to the group `cn=developers,ou=groups,dc=example,dc=org`. Identify:

1. Which is the entry and which is the DN?
2. Which classes does the user entry need, and which attributes are required?
3. What should be updated on the group entry to represent membership?
4. Which filter finds only Linh's account under `ou=people`?

**Suggested solution.** The user entry has DN `uid=linh,ou=people,dc=example,dc=org` and can declare `top`, `person`, `organizationalPerson`, and `inetOrgPerson`. At a minimum it needs `cn` and `sn` from the `person` class chain, along with `uid: linh` to match the chosen RDN (assuming naming policies allow it). On the `groupOfNames` group entry, add a value `member: uid=linh,ou=people,dc=example,dc=org`. With base `ou=people,dc=example,dc=org` and scope `subtree`, you can use the filter `(&(objectClass=inetOrgPerson)(uid=linh))`. All changes must still satisfy the server's schema and permissions.

## Takeaways

A Spring LDAP request typically follows this mental model: **choose a DN branch → find or identify an entry → read/write attributes → check object classes and schema → apply access permissions and handle the LDAP response**. Once you clearly distinguish the directory service (system), entry (object), attribute (data), and object class (constraints), reading LDIF, writing filters, mapping results with Spring LDAP, and troubleshooting schema/DN errors become much easier.
