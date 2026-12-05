# The Directory Information Tree (DIT) and parent–child relationships

In **Spring Data LDAP**, Java objects are mapped from entries residing in a **directory information tree**. To understand why a repository finds or fails to find a user, why a DN needs its full parent branch, or why moving an entry changes its identity, you first need to understand how LDAP organizes data into a **DIT (Directory Information Tree)**.

This lesson focuses on the DIT structure and **parent–child** relationships between entries. Concepts around schema, `objectClass`, search filters, `LdapTemplate`, and repositories are included just enough to show how the tree model directly affects operations in a Java application.

After this lesson, you will be able to:

- Identify **entry**, **attribute**, **RDN**, **DN**, **naming context**, and **Root DSE**.
- Determine the parent, children, siblings, and ancestors of an entry from its DN.
- Distinguish DIT tree relationships from business relationships such as department, manager, or group membership.
- Explain how search base, search scope, and filter determine the queried set of entries.
- Apply the DIT model when mapping entities, searching, and renaming/moving entries through Spring LDAP and Spring Data LDAP.

## 1. What is a DIT?

The **Directory Information Tree (DIT)** is the logical hierarchical model of **entries** in an LDAP directory service. Each entry contains a set of attributes, such as `uid`, `cn`, `sn`, `mail`, or `objectClass`. An entry has a unique **Distinguished Name (DN)** within the scope of the directory managed by the server.

An illustrative DIT:

```text
dc=example,dc=org
├── ou=people
│   ├── uid=lan
│   └── uid=minh
├── ou=teams
│   ├── cn=backend
│   └── cn=qa
└── ou=services
    └── uid=inventory-app
```

Each label in the diagram represents the **RDN (Relative Distinguished Name)** of the corresponding entry. Written in full, the `uid=lan` entry has the DN:

```text
uid=lan,ou=people,dc=example,dc=org
```

By LDAP DN string convention, the **entry's own** RDN is on the left; ancestor RDNs appear progressively to the right. The parent DN of `uid=lan` is `ou=people,dc=example,dc=org`; the grandparent DN is `dc=example,dc=org`.

The DIT is a **logical tree of names and entries**; it does not imply that the server stores data as filesystem folders or has a matching physical layout on disk. Nor is it required to mirror an enterprise's actual organizational chart.

## 2. Entry, attribute, RDN, and DN

### 2.1. Entry and attribute

An example person entry can be represented in LDIF (*LDAP Data Interchange Format*):

```ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Nguyen Thi Lan
sn: Nguyen
mail: lan@example.org
```

- `dn` is the entry's position and identifier in the DIT; this line belongs to the LDIF representation, not a regular content attribute like `cn`.
- `objectClass` describes the schema classes the entry conforms to. `inetOrgPerson` inherits from classes such as `organizationalPerson` and `person`.
- `uid`, `cn`, `sn`, `mail` are attributes of the entry. An attribute may have one or multiple values depending on the schema and attribute type.
- The schema defines which attributes are **required** (MUST), which are **allowed** (MAY), value types, and matching rules.

For `inetOrgPerson`, `cn` and `sn` are required attributes inherited through the `person` class. When creating an entry, having a valid DN alone is not enough; the entry must also satisfy the schema and the permissions of the acting account.

### 2.2. RDN as an entry's label under its immediate parent

In the DN:

```text
uid=lan,ou=people,dc=example,dc=org
└─┬──┘ └───┬───┘ └─────┬──────┘
  │        │           └─ RDNs of higher ancestors
  │        └─ RDN of the parent entry
  └─ RDN of the current entry
```

The user's RDN is `uid=lan`. A typical RDN has the form `attributeType=value`, though LDAP also supports **multi-valued RDNs**, such as `cn=Lan+uid=lan` (components joined with `+`). Attributes used in an RDN must conform to the directory's naming rules and schema.

**An RDN only needs to be distinct under the same parent.** Therefore, two entries sharing the RDN `uid=lan` can still exist in two different branches:

```text
uid=lan,ou=people,dc=example,dc=org
uid=lan,ou=contractors,dc=example,dc=org
```

Conversely, two distinct entries cannot have the exact same DN under a single parent; the directory treats that as a name collision.

### 2.3. DN as the full hierarchical name path

A DN is formed by joining the current RDN with the sequence of ancestor RDNs. Each `name=value` pair in a DN is an **RDN**, not a search filter.

| Component | Example | Meaning |
| --- | --- | --- |
| RDN | `uid=lan` | Relative name of the entry under its parent |
| DN | `uid=lan,ou=people,dc=example,dc=org` | Distinguished name of the entry in the DIT |
| Parent DN | `ou=people,dc=example,dc=org` | Entry directly containing `uid=lan` |
| Attribute `uid` | `uid: lan` | Attribute data on the entry |
| Filter | `(uid=lan)` | Search condition matching entries with `uid` |

`dc` typically represents a *domain component*, `ou` usually denotes *organizational unit*, `cn` is *common name*, and `uid` is *user identifier*. These are common attribute types, **not fixed tree levels**: a valid DIT may use RDNs of other types according to the server's schema and naming rules.

### 2.4. A DN is not an arbitrary comma-delimited string

RDN values may contain commas, plus signs, or special characters. For example, if `cn` has the value `Lan, QA`, the DN must escape the comma inside the value:

```text
cn=Lan\, QA,ou=people,dc=example,dc=org
```

Therefore, **do not** use `dn.split(",")` to inspect DN levels and do not concatenate raw input to build a DN. Java/JNDI supports `javax.naming.ldap.LdapName`/`Rdn`; Spring LDAP provides `LdapNameBuilder`. They represent and escape DNs properly. DN escaping follows RFC 4514; escaping **search filter** values follows a different rule under RFC 4515.

## 3. Parent–child, sibling, and ancestor relationships

Given the tree:

```text
dc=example,dc=org                        (A)
├── ou=people                             (B)
│   ├── uid=lan                           (C)
│   └── uid=minh                          (D)
└── ou=teams                              (E)
    └── cn=backend                        (F)
```

We have the following relationships:

| Relationship | Example | Interpretation |
| --- | --- | --- |
| **Parent** | B is the parent of C | B's DN is obtained by removing the first RDN from C's DN |
| **Child (direct child)** | C is a child of B | C's DN adds exactly one RDN to the left of B's DN |
| **Sibling** | C and D are siblings | Share the same parent DN B but have different RDNs |
| **Ancestor** | A is an ancestor of C | A's DN is a valid RDN suffix of C's DN |
| **Descendant** | F is a descendant of A | The path from A to F passes through E |
| **Subtree** | B along with C and D | Consists of entry B and all of its descendants |

The statement "the parent's DN is the child's DN with its first RDN removed" applies to the **standard DN presentation form**. Java `Name` APIs have their own component numbering; you should not infer index order in `LdapName` from display order without checking the API contract.

### 3.1. The parent entry must exist

In the normal case, before adding `uid=lan,ou=people,dc=example,dc=org`, the parent branch `ou=people,dc=example,dc=org` must already exist and be part of a naming context served by the server. Creating a child DN when its parent does not exist usually causes a **No Such Object** error, even if the new entry's attributes are completely valid.

Similarly, deleting a parent entry that still has children is usually rejected. To delete an entire branch, you must handle the child entries first or use a dedicated subtree deletion mechanism if the directory supports it and the user has sufficient permissions. You should not assume deleting a parent automatically performs a recursive delete.

### 3.2. Naming context and Root DSE

`dc=example,dc=org` often acts as a **naming context** (suffix) managed by a server. This entry is the root of the data branch in the example, but it is not the same as the **Root DSE**.

The **Root DSE** is a special entry accessed with an **empty DN** (`""`), typically used to advertise the capabilities of an LDAP server, such as the list of `namingContexts`, LDAP version, and supported controls/extensions. The Root DSE occupies a special place in the directory model; it is not the `dc=example,dc=org` entry and is not user data created with `objectClass=domain`.

A server can serve multiple naming contexts or referrals to other servers. Therefore, you should not assume all data in an organization lives under a single `dc=...`.

## 4. What does the DIT express and what does it not?

A common layout separates users, groups, and service accounts into branches such as `ou=people`, `ou=groups`, and `ou=services` to simplify authorization, policy application, or search scoping. However, **the parent–child relationship in a DIT is purely a name-location relationship**.

Other business semantics must be represented separately:

- `uid=lan` residing under `ou=people` does **not** mean Lan reports directly to an `organizationalUnit` in an HR reporting hierarchy.
- A user entry belonging to the backend group does not need to reside under the `cn=backend` entry; group membership is typically stored in attributes such as `member` or `uniqueMember` on the group entry, depending on the schema/server.
- Direct manager reporting can be represented by a DN-referencing attribute, such as `manager`, which is independent of the parent DN in the DIT.
- `ou=Engineering` inside an entry may be an **attribute value**; it does not force the entry to reside under an `ou=Engineering` container.

Example:

```ldif
dn: cn=backend,ou=teams,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: backend
member: uid=lan,ou=people,dc=example,dc=org
member: uid=minh,ou=people,dc=example,dc=org
```

The `backend` group lives in the `ou=teams` branch, while the users live in `ou=people`. The `member` attributes reference the users' DNs; they **do not make the users children of the group entry**. With `groupOfNames`, the schema typically requires at least one `member` when creating the entry.

## 5. Schema and naming rules in the tree

The **LDAP schema** defines `attributeType`, `objectClass`, matching rules, and other constraints. An entry with a syntactically valid DN can still be rejected by the directory if it violates the schema.

For example, the `ou=people` and `ou=teams` entries might look like:

```ldif
dn: ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people
```

Meanwhile, user entries use `inetOrgPerson`, and group entries use `groupOfNames`. Each type has a different set of required and allowed attributes.

In some directories, schema constructs such as **name forms** and **DIT structure rules**, or server-specific configuration, can also restrict which RDN types or entry types are permitted under a particular parent. Application design must match the target directory; do not assume every LDAP server enforces the same tree policy.

Some DIT design factors to consider:

| Factor | Design question |
| --- | --- |
| RDN | Should you use `uid`, `cn`, or another attribute that is stable enough and easy to keep unique under the same parent? |
| Container | Branch by users/groups/services or by region/department? |
| Search scope | Will the application usually search under one OU or scan an entire subtree? |
| ACLs/permissions | Which branches can the application account read/write, and can it rename DNs or create child entries? |
| Organizational changes | When someone changes departments, does the user's DN have to change? |
| DN references | If a DN changes, are `member`, `manager`, or external references updated? |

## 6. How the DIT directly affects LDAP queries

Every search has three distinct parts: **search base**, **search scope**, and **filter**. The DIT determines which entries lie within the searchable region, while the filter determines which entries in that region match the criteria.

Suppose the tree has an additional sub-branch:

```text
dc=example,dc=org
└── ou=people
    ├── uid=lan
    ├── uid=minh
    └── ou=contractors
        └── uid=mai
```

When the search base is `ou=people,dc=example,dc=org`:

| Search scope | Entries considered (before applying the filter) |
| --- | --- |
| `OBJECT` / `BASE` | Only `ou=people` |
| `ONELEVEL` | Direct children: `uid=lan`, `uid=minh`, `ou=contractors` |
| `SUBTREE` | `ou=people` and all descendants: Lan, Minh, Contractors, Mai |

Note: the examples list RDNs for brevity; the actual DNs still include all ancestors up to the suffix. If you use the filter `(objectClass=inetOrgPerson)`, container entries will not match. With `ONELEVEL`, `uid=mai` two levels deep **cannot be returned** even if the filter matches completely.

### 6.1. A practical query scenario

Goal: find the user named Lan located directly under the `ou=people` branch.

```text
Search base : ou=people,dc=example,dc=org
Search scope: ONELEVEL
Filter      : (&(objectClass=inetOrgPerson)(uid=lan))
```

With the same filter but `SUBTREE` scope, if there is another `uid=lan` in `ou=contractors`, both entries may match. That is why **the filter `(uid=lan)` alone does not guarantee a single result** across the entire DIT: DN uniqueness is defined within the tree structure, whereas enterprise-wide uniqueness of the `uid` attribute depends on a separate policy.

### 6.2. Searching with `LdapTemplate`

Spring LDAP example (commonly used beneath Spring Data LDAP) with a context base of `dc=example,dc=org`:

```java
import java.util.List;
import javax.naming.directory.SearchControls;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;

public class DirectorySearchService {
    private final LdapTemplate ldapTemplate;

    public DirectorySearchService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> directPeopleNames() {
        LdapQuery query = LdapQueryBuilder.query()
                .base("ou=people")
                .searchScope(SearchControls.ONELEVEL_SCOPE)
                .where("objectClass").is("inetOrgPerson");

        return ldapTemplate.search(query,
                (AttributesMapper<String>) attrs ->
                        (String) attrs.get("cn").get());
    }
}
```

In the hypothetical setup above, `.base("ou=people")` is relative to the context base `dc=example,dc=org`. Replace `ONELEVEL_SCOPE` with `SUBTREE_SCOPE` to also find user entries in child OUs. The library handles the connection and executes the search, but it **does not guess** the DIT scope intended by your business logic.

## 7. Mapping DNs and entries to Spring Data LDAP entities

In Spring Data LDAP, an entity is typically annotated with `@Entry`, LDAP attributes are mapped with `@Attribute`, and the DN field is represented via `@Id` of type `javax.naming.Name`:

```java
import java.util.List;
import javax.naming.Name;
import org.springframework.data.ldap.repository.LdapRepository;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(base = "ou=people", objectClasses = {"inetOrgPerson"})
public class Person {
    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "sn")
    private String surname;

    // Appropriate constructors, getters/setters, or entity accessors.
}

interface PersonRepository extends LdapRepository<Person> {
    List<Person> findByUid(String uid);
}
```

`@Entry(base = "ou=people")` declares the base branch for this entity type within the configured LDAP context, while `@Id Name dn` identifies the specific entry. A repository query by `uid` can return multiple entries if `uid` is repeated across child OUs and the query scope allows it. The example uses `List<Person>` so it does not assume `uid` is unique across the whole tree; using a single return type or `Optional` must match actual uniqueness guarantees and the capabilities of the Spring Data LDAP version in use.

**Distinguishing the two kinds of mapping:**

- `@Attribute(name = "uid")` maps the **LDAP attribute value** to a Java field.
- `@Id Name dn` maps the **DN of the entire entry**, including its position in the DIT.

`uid` can be a business attribute and also serve as the RDN, but it **does not replace** the full DN. To represent the RDN explicitly in create/update operations, Spring LDAP ODM also provides `@DnAttribute`; only use it once you understand how that field is synchronized with the DN and the entity's naming rules.

### 7.1. Building DNs with an API instead of string concatenation

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

public Name personDn(String uid) {
    return LdapNameBuilder.newInstance("ou=people")
            .add("uid", uid)
            .build();
}
```

If `LdapContextSource` is configured with base `dc=example,dc=org`, the returned relative name represents the entry `uid=<value>,ou=people` under that base. `LdapNameBuilder` handles escaping RDN values according to DN syntax, preventing errors when `uid` contains commas or characters that require encoding. If you want to build an absolute DN outside the configured context, include all corresponding RDNs and check the requirements of the API being called.

Do not use string concatenation like the following with user-supplied input:

```java
// Avoid doing this: uid may contain commas, plus signs, equals signs, etc.
String dn = "uid=" + userUid + ",ou=people,dc=example,dc=org";
```

Note: **DN/RDN** escaping differs from **filter** escaping; to build `(uid=...)` safely, use `LdapQueryBuilder` or a filter builder rather than embedding a raw DN string directly into a filter expression.

## 8. Renaming and moving entries changes the DIT structure

When changing the RDN or moving to another parent, **the entry's DN changes**, even though its business attributes may remain unchanged.

Example:

```text
Before: uid=lan,ou=people,dc=example,dc=org
After:  uid=lan,ou=staff,dc=example,dc=org
```

This is a parent change. An example of changing the RDN within the same parent:

```text
Before: uid=lan,ou=people,dc=example,dc=org
After:  uid=lan.nguyen,ou=people,dc=example,dc=org
```

LDAP provides the **Modify DN** operation to rename an entry; the extent to which moving to a new parent or changing the RDN is supported depends on server capabilities, configuration, and permissions. Spring LDAP provides corresponding rename APIs, but you must verify the target directory's behavior, especially when moving across naming contexts or across servers.

Additional considerations:

1. **The new parent must exist**, and the executing account must have the necessary tree-modification/rename permissions.
2. **The new RDN must be unique under the new parent** and comply with the schema/naming rules.
3. **Descendants may have their names affected**: if an entire branch is moved, the full DNs of entries beneath it also change with their tree position.
4. **DN references** (`member`, `manager`, external application configs, caches, ACLs) may need updating. Some servers support automatic referential integrity, but you must not assume it is enabled.
5. **The RDN and its attribute** must remain consistent according to the operation options/server settings (such as keeping or removing the old RDN value on rename).

For Spring Data LDAP applications, the DN serves as the entity identifier. When the DN changes, `findById`/`lookup` calls using the old name may no longer find the entry. Therefore, choose a reasonably stable RDN, plan DN changes carefully, and test referencing links before modifying the real DIT structure.

## 9. Common mistakes

| Misconception | Reality | How to verify |
| --- | --- | --- |
| `(uid=lan)` uniquely identifies an entry | The filter can match multiple entries in different branches | Specify search base/scope, inspect full DNs |
| `ou=people` is automatically an attribute of every entry beneath it | `ou=people` is the container's RDN; children do not automatically inherit that attribute | Inspect each entry's attributes instead of inferring from branch names |
| Providing a valid DN lets you create a child even if the parent does not exist | Normally the parent entry must exist and be allowed to have children | Check naming context, parent, schema, and permissions |
| `ONELEVEL` searches descendant levels as well | `ONELEVEL` only considers direct child entries | Compare results with `SUBTREE` |
| A DN is a filesystem path | DNs follow RFC 4514 with specific escaping rules and RDN ordering | Use `LdapName`/`LdapNameBuilder` |
| Moving an entry between OUs only requires editing the `ou` attribute | Changing tree location changes the DN, requiring Modify DN or an appropriate server mechanism | Check the DN before and after the change |
| Deleting an OU automatically deletes all users underneath | Servers typically reject deleting non-leaf entries | Plan descendant deletion and check permissions |
| The DIT tree equals the company org chart | Reporting/group permissions usually require dedicated reference attributes | Check `manager`, `member`, schema, and policies |

## 10. Self-check exercises

Consider the following DIT:

```text
dc=example,dc=org
├── ou=people
│   ├── uid=lan
│   └── ou=contractors
│       └── uid=mai
└── ou=groups
    └── cn=backend
```

**Exercise 1.** Write the full DN of `uid=mai`, and identify its parent, ancestors, and siblings.

*Suggested answer:* The DN is `uid=mai,ou=contractors,ou=people,dc=example,dc=org`. Its parent is `ou=contractors,ou=people,dc=example,dc=org`; other ancestors include `ou=people,dc=example,dc=org` and `dc=example,dc=org`. In the given tree, `uid=mai` has no listed siblings.

**Exercise 2.** Search for `inetOrgPerson` entries under `ou=people` using `ONELEVEL` and `SUBTREE` scopes. Given that `uid=lan` and `uid=mai` are `inetOrgPerson` entries, how do the results differ?

*Suggested answer:* `ONELEVEL` finds `uid=lan` but not `uid=mai`; `SUBTREE` finds both. The `ou=contractors` container does not match `objectClass=inetOrgPerson`.

**Exercise 3.** Two `uid=lan` entries exist at `ou=people` and `ou=contractors`. Do they violate LDAP DN uniqueness?

*Suggested answer:* No, because their full DNs differ. Business policy might still require system-wide `uid` uniqueness, which must be checked separately.

**Exercise 4.** Group `cn=backend` has a `member` attribute pointing to `uid=lan,ou=people,...`. Is Lan a child of `cn=backend` in the DIT?

*Suggested answer:* No. That is a membership relationship expressed via DN reference; Lan's parent remains `ou=people,...`.

**Exercise 5.** If you want to move `uid=mai` directly under `ou=people`, what do you need to consider?

*Suggested answer:* The new parent, the new DN, whether the RDN collides, Modify DN permissions, server support, and any DN references depending on the old name.

## 11. Takeaways

- The **DIT** is a logical tree of entries; each entry has attributes and a **DN** identifying its position in the tree.
- The **RDN** is the relative name under a parent; the **DN** is the sequence of RDNs from the current entry through its ancestors, expressing parent–child relationships.
- LDAP searches depend on **base + scope + filter**: the right filter with the wrong branch or scope will still yield unexpected results.
- Schema, `objectClass`, and access permissions govern which entries, attributes, and operations are valid; the DIT structure does not automatically represent every business relationship.
- In **Spring Data LDAP**, `@Id Name dn` represents tree identity, while `@Attribute` represents data. Use JNDI/Spring LDAP DN APIs to build names safely and mind the consequences of changing DNs.

**References:**

- RFC 4512 — *LDAP: Directory Information Models* (entry, DIT, naming context, schema): https://www.rfc-editor.org/rfc/rfc4512
- RFC 4514 — *LDAP: String Representation of Distinguished Names*: https://www.rfc-editor.org/rfc/rfc4514
- RFC 4511 — *LDAP: The Protocol* (search scope, Modify DN): https://www.rfc-editor.org/rfc/rfc4511
- [Spring LDAP Reference Documentation](https://docs.spring.io/spring-ldap/reference/)
- [Spring Data LDAP Reference Documentation](https://docs.spring.io/spring-data/ldap/reference/)
