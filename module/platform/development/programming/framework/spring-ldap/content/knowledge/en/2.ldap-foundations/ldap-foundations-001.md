# Directory Information Tree (DIT) and Tree Structure

In LDAP, data is organized into a **Directory Information Tree (DIT)**: a hierarchical structure composed of **entries** (directory records). Understanding the DIT is essential for determining the correct Distinguished Name (DN), choosing where to start a search, limiting query scope, and manipulating entries with **Spring LDAP**.

This lesson belongs to the **LDAP Foundations** chapter, laying the groundwork for using `LdapTemplate`, `LdapClient`, or Object-Directory Mapping (ODM) when working with an LDAP directory service.

**After this lesson, you will be able to:**

- Read a DIT diagram and identify parent entries, child entries, branches, and subtrees.
- Distinguish between entry, attribute, RDN, DN, naming context, and Root DSE.
- Determine the full DN from an entry's position; choose the right search base and search scope.
- Apply the tree model when querying LDAP with Spring LDAP and avoid duplicating the base DN.

## 1. What is a DIT?

LDAP (Lightweight Directory Access Protocol) provides a way to access directory data. The basic unit of data is the **entry**; each entry has a unique distinguished name within the relevant directory tree and contains a collection of **attributes**.

Entries are arranged in a **parent–child** relationship. An entry can have multiple direct child entries, but a specific entry has only one direct parent position in the DIT. The entries beneath a node form a **subtree**.

For example, an organization managing users, groups, and applications on an LDAP server:

```text
dc=example,dc=com
├── ou=People
│   ├── uid=an
│   └── uid=binh
├── ou=Groups
│   ├── cn=Developers
│   └── cn=Support
└── ou=Applications
    └── cn=Payroll
```

In the diagram, each line represents **one entry** and only shows the **Relative Distinguished Name (RDN)** at each level for readability. The full DN of `uid=an` is:

```text
uid=an,ou=People,dc=example,dc=com
```

The `ou=People` branch contains two user entries. The `ou=Groups` branch contains group entries. They are sibling branches because they share the same parent entry, `dc=example,dc=com`.

A DIT is a **hierarchical namespace**, not a relational table. Business relationships such as "user An belongs to the Developers group" are typically represented by **attribute values referencing a DN**, rather than necessarily by a parent–child relationship. For instance, the group entry `cn=Developers,ou=Groups,dc=example,dc=com` might contain the attribute:

```ldif
member: uid=an,ou=People,dc=example,dc=com
```

User An still resides under `ou=People`, even while being a member of a group under `ou=Groups`.

### Components in the Tree

| Concept | Meaning | Example |
| --- | --- | --- |
| Entry | A data node with a DN and attributes | User `uid=an,...` |
| Attribute | A piece of information on an entry; may have one or more values per the schema | `cn`, `mail`, `member` |
| Parent | The entry at the level immediately above | The parent of `uid=an,...` is `ou=People,...` |
| Child | The entry at the level immediately below | `uid=an` is a child of `ou=People` |
| Sibling | Entries that share the same parent | `uid=an` and `uid=binh` |
| Branch/subtree | An entry and all of its descendants | The `ou=Groups` branch |
| Leaf | An entry that currently has no children | `cn=Payroll,...` in the example |

Not every entry is a "folder" containing children: a user entry can still be a parent node if the system's design and schema allow it. `ou` is simply a common naming convention for organizational branches, not a mandatory rule requiring every intermediate node to use `ou`.

## 2. DN and RDN: Reading Paths in the DIT

**RDN (Relative Distinguished Name)** identifies an entry **relative to its parent entry**. For example: `uid=an`, `ou=People`, `dc=example`.

**DN (Distinguished Name)** is the sequence of RDNs that specifies the path to an entry. The standard LDAP string format puts **the RDN of the most specific entry on the left**, followed by parent levels to the right:

```text
uid=an,ou=People,dc=example,dc=com
│      │         │          └── dc=com
│      │         └───────────── dc=example
│      └─────────────────────── ou=People
└────────────────────────────── uid=an
```

To find the **direct parent** of an entry, drop the leftmost RDN from the DN:

- Current DN: `uid=an,ou=People,dc=example,dc=com`.
- Parent DN: `ou=People,dc=example,dc=com`.
- Grandparent DN: `dc=example,dc=com`.

Moving from parent to child means **prepending a new RDN to the left** of the DN. For example, adding `uid=chi` under `ou=People,dc=example,dc=com` produces the DN `uid=chi,ou=People,dc=example,dc=com`.

### Common Naming Components

| RDN Prefix | Attribute | Typical Purpose |
| --- | --- | --- |
| `dc` | `domainComponent` | Splits a name by domain components, e.g., `dc=example,dc=com` |
| `ou` | `organizationalUnitName` | Organizational unit or logical branch, e.g., `ou=People` |
| `o` | `organizationName` | Organization name, e.g., `o=Example Corp` |
| `cn` | `commonName` | Common name of an object, group, or service |
| `uid` | `userId` | User identifier by directory convention |

These are **attributes used for naming**, not rigid folder types. For example, a person may be named using `uid=an` or `cn=An Nguyen` depending on the schema and naming rules.

**Two important rules:**

1. **RDNs must distinguish child entries under the same parent.** Two entries with the same RDN (under the server's name matching rules) cannot exist under the same parent entry. However, `uid=an,ou=People,...` and `uid=an,ou=Contractors,...` can coexist because their full DNs differ.
2. **A DN expresses position in the tree.** When renaming an RDN or moving an entry to another parent, the entry's DN changes; the DNs of its descendants are also affected according to the new structure. Applications should not assume a DN is a permanently immutable identifier.

According to RFC 4514, an RDN can occasionally contain **multiple attribute–value pairs** joined by `+` (for example, `cn=An Nguyen+uid=an`). When a DN value contains special characters such as a comma, it must be properly escaped: `cn=Doe\, Jane,ou=People,dc=example,dc=com`. Do not construct DNs by concatenating arbitrary input strings.

## 3. Naming Context, Base DN, and Root DSE

### What is a Naming Context?

An LDAP server can serve one or more **naming contexts** (the subtrees provided by the server). `dc=example,dc=com` in the example is the **starting point of a naming context**. This is also commonly the *suffix* that an administrator configures for the directory database.

A naming context **does not necessarily** always start with `dc`: systems may use `o=Example` or another naming structure. And `dc=example,dc=com` is merely a conventional LDAP name; it does not make records in LDAP automatically synchronize with DNS.

### Where is the Root DSE Located?

The **Root DSE** (Root Directory Specific Entry) is a special entry belonging to **each LDAP server**, accessed via the empty DN `""`. It describes server capabilities and information, such as the `namingContexts` attribute if the server publishes it.

The Root DSE **is not the `dc=example,dc=com` entry**, and **does not reside within a regular naming context**. Therefore, you must not assume that LDAP always has a `dc=com` entry or a single "root" entry containing every suffix. Different servers may publish different naming contexts.

Example of querying the Root DSE using a command-line tool (depending on server and access permissions):

```bash
ldapsearch -x -H ldaps://ldap.example.com:636 \
  -b "" -s base "(objectClass=*)" namingContexts
```

This query sets the **search base to the empty DN** and the **scope to `base`**. If the server allows returning `namingContexts`, one value might be `dc=example,dc=com`.

### Distinguishing Three Types of Base

| Name | Role | Example |
| --- | --- | --- |
| Naming context/suffix | Root point of the subtree served by the server | `dc=example,dc=com` |
| `ContextSource.base` in Spring LDAP | Base DN configured by the application so regular operations use relative DNs | `dc=example,dc=com` |
| Search base of a query | Entry where the search operation begins evaluation | `ou=People,dc=example,dc=com` |

These three values are often closely related but **are not synonymous**. A search base can be a very small branch inside a naming context.

## 4. What Does an Entry Contain? Schema Constrains Data Shape

The DIT describes an entry's **location**; the **schema** describes which `objectClass` values and `attribute`s an entry is allowed or required to have.

Below is a sample set of entries in **LDIF** (LDAP Data Interchange Format). The example illustrates part of the tree above; entries `uid=binh`, `cn=Support`, and the `ou=Applications` branch can be added similarly.

```ldif
dn: dc=example,dc=com
objectClass: top
objectClass: domain
dc: example

dn: ou=People,dc=example,dc=com
objectClass: top
objectClass: organizationalUnit
ou: People

dn: uid=an,ou=People,dc=example,dc=com
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an
cn: An Nguyen
sn: Nguyen
mail: an@example.com

dn: ou=Groups,dc=example,dc=com
objectClass: top
objectClass: organizationalUnit
ou: Groups

dn: cn=Developers,ou=Groups,dc=example,dc=com
objectClass: top
objectClass: groupOfNames
cn: Developers
member: uid=an,ou=People,dc=example,dc=com
```

Explanation:

- `dn` indicates **position in the tree**. The order of components in the DN is not the order of attributes inside the entry.
- `objectClass` determines the set of attributes that conform to the schema. `inetOrgPerson` is a common user entry type; the `person`/`organizationalPerson`/`inetOrgPerson` classes inherit their respective requirements.
- `cn` is the common/display name, `sn` is the surname, and `mail` is the email address. `uid=an` in the RDN corresponds to the `uid: an` attribute value on the entry.
- `groupOfNames` represents a group using the `member` attribute whose value is the **DN of the member**. Group membership does not change the user's location in the DIT.

When practicing against a specific server, you must inspect the installed schema: each `objectClass` defines required attributes, allowed attributes, and matching rules. Entry modification permissions, naming policies, and the ability to create entry types also depend on server configuration.

## 5. Searching in the Tree: Base, Scope, and Filter

An LDAP search operation typically has three main parts:

1. **Base DN**: which entry to start at?
2. **Scope**: how many levels deep to evaluate?
3. **Filter**: among the evaluated entries, which ones satisfy the condition?

Suppose the base is set to `ou=People,dc=example,dc=com` and the data matches the diagram in section 1.

| Scope | Evaluation Range | Entries Evaluated in Example |
| --- | --- | --- |
| `BASE` / `OBJECT` | Only the base entry itself | `ou=People` |
| `ONELEVEL` | Only direct children, excluding the base | `uid=an`, `uid=binh` |
| `SUBTREE` | The base and all descendant levels | `ou=People`, `uid=an`, `uid=binh` |

**The filter is applied within the selected scope.** For example, with `SUBTREE` and the filter `(objectClass=inetOrgPerson)`, the `ou=People` entry is not returned because it does not match the filter; only matching user entries are returned. Do not confuse **entries evaluated by the scope** with **entries actually returned**.

Example of finding user `uid=an` under the People branch:

```bash
ldapsearch -x -H ldaps://ldap.example.com:636 \
  -b "ou=People,dc=example,dc=com" \
  -s one "(uid=an)" dn cn mail
```

In the command above, `-b` specifies the base, `-s one` specifies a one-level scope, and `(uid=an)` is the filter. `-x` requests simple authentication; a command without bind parameters will typically attempt anonymous access. Whether results are returned depends on the data, authentication policy, and read permissions on the server.

### Choosing Scope by Goal

- **Read a single entry whose DN is already known**: use lookup or `BASE` scope.
- **List users placed directly under `ou=People`**: use `ONELEVEL`.
- **Find users located across multiple nested child OUs** (e.g., `ou=Engineering,ou=People,...`): use `SUBTREE` starting from `ou=People`.

Set the base as close to the target data region as possible. An overly broad scope can increase query cost, hit result size limits, or allow out-of-scope business data into the results.

## 6. Connection to Spring LDAP

Spring LDAP provides APIs such as `LdapTemplate`, `LdapClient`, and ODM to work with entries in Java. The DIT determines **which DN must be passed to the API** and **which branch the query must start from**.

### 6.1. Configuring `ContextSource` with a Base DN

Example Spring bean configuration (the URL, bind DN, and illustrative tree must be replaced with values from your actual system):

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
public class LdapConfig {

    @Bean
    LdapContextSource contextSource() {
        LdapContextSource source = new LdapContextSource();
        source.setUrl("ldaps://ldap.example.com:636");
        source.setBase("dc=example,dc=com");
        source.setUserDn(
            "cn=reader,ou=ServiceAccounts,dc=example,dc=com"
        );
        source.setPassword(System.getenv("LDAP_BIND_PASSWORD"));
        return source;
    }

    @Bean
    LdapTemplate ldapTemplate(LdapContextSource source) {
        return new LdapTemplate(source);
    }
}
```

When `ContextSource` has `base = dc=example,dc=com`, DNs used in regular Spring LDAP operations are interpreted as **relative to this base**:

| Relative DN Passed to Spring LDAP | Full DN on Server |
| --- | --- |
| `""` | `dc=example,dc=com` |
| `ou=People` | `ou=People,dc=example,dc=com` |
| `uid=an,ou=People` | `uid=an,ou=People,dc=example,dc=com` |

**Common mistake:** setting `source.setBase("dc=example,dc=com")` and still passing `ou=People,dc=example,dc=com` as the search base. This can cause the suffix to be appended twice and result in entry-not-found errors. In this example, pass only `ou=People` to the query.

If you need to construct a **full DN as an attribute value** such as `member`, you must use the appropriate absolute DN; relative DNs only apply to operations anchored to `ContextSource.base` and are not automatically valid for attributes holding DNs.

### 6.2. Searching Entries by Branch with `LdapTemplate`

The following example retrieves `cn` for entries with `objectClass=inetOrgPerson` **located directly under** `ou=People`:

```java
import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.SearchScope;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

public class PeopleDirectory {
    private final LdapTemplate ldapTemplate;

    public PeopleDirectory(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> listDirectPeople() {
        return ldapTemplate.search(
            query()
                .base("ou=People")
                .searchScope(SearchScope.ONELEVEL)
                .where("objectClass").is("inetOrgPerson"),
            (AttributesMapper<String>) attrs ->
                attrs.get("cn").get().toString()
        );
    }
}
```

In the code snippet:

- `base("ou=People")` selects the People branch **relative** to the configured base.
- `SearchScope.ONELEVEL` evaluates only direct children. Change to `SearchScope.SUBTREE` to include child OUs.
- `where("objectClass").is("inetOrgPerson")` builds an LDAP filter. When filtering by user input, use this filter-builder API instead of concatenating unescaped filter strings.
- `AttributesMapper` converts the attributes of each found entry into a Java value.

`LdapClient` also offers a fluent search style, and ODM lets you bind DNs to Java objects with annotations such as `@Entry`, `@Id`, and `@DnAttribute`. Regardless of which API is used, the meaning of base, DN, and branches remains the same.

### 6.3. Building DNs with `LdapNameBuilder`

When a user supplies an RDN value (such as `uid`), do not manually write `"uid=" + uid + ",ou=People"`. Commas, plus signs, backslashes, and special characters in the value can produce a malformed DN.

Spring LDAP provides `LdapNameBuilder` to construct DNs and escape the value parts:

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

public Name userDnRelativeToContextBase(String uid) {
    return LdapNameBuilder.newInstance()
        .add("ou", "People")
        .add("uid", uid)
        .build();
}
```

With `uid = "an"`, the result is `uid=an,ou=People`. When passing this DN to `LdapTemplate` using the configuration in section 6.1, the server accesses the entry `uid=an,ou=People,dc=example,dc=com`.

**DN escaping and LDAP filter escaping are two different things.** Use `LdapNameBuilder` for DNs; use Spring LDAP's filter builder or the corresponding filter escaping mechanism for query conditions.

## 7. Practical DIT Design: Organizing Branches for Operability

There is no single DIT that fits every system. Branches can be organized by object type (People/Groups/Services), business unit (Engineering/Sales), geography, or a multi-level combination.

For example, if you frequently query all employees, an `ou=People` structure is a straightforward starting point. If you need access control, delegated administration, or independent OU synchronization, splitting into `ou=Engineering,ou=People` and `ou=Sales,ou=People` may be appropriate. However, each additional level affects DNs, search scope, and moving entries.

Several design principles:

1. **Choose consistent RDN naming**, such as `uid` for users and `cn` for groups. Verify uniqueness under the same parent and check schema requirements.
2. **Avoid moving entries frequently.** Moving an entry or changing its RDN changes its DN; applications storing DNs and referencing relationships may need corresponding updates. Whether the server supports moves and reference handling depends on its implementation/configuration.
3. **Separate tree structure from business relationships.** Group membership should be modeled with appropriate group attributes rather than placing user entries inside group entries solely to represent membership.
4. **Keep the search base sufficiently narrow** and apply appropriate filters, result limits/pagination, and timeouts for large datasets. Access control policies may hide portions of the DIT from the bind account.
5. **Ensure secure connections.** Queries or binds against a real directory require TLS (LDAPS or StartTLS) with certificate verification; do not hardcode bind passwords in source code.

### Common Pitfalls to Avoid

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| `No Such Object` even though the entry is visible in the diagram | Wrong search base, duplicated suffix, entry does not exist yet, or server restricts results by permissions | Re-check the DN, `ContextSource.base`, actual branch, and bind permissions |
| `ONELEVEL` cannot find users nested in child OUs | Scope only evaluates direct children | Use `SUBTREE` when all descendants are needed |
| Found the group but cannot find users in the Groups branch | Membership is stored as `member` values pointing to DNs in People | Read the `member` attribute and look up entries by DN |
| Two people sharing the same `cn` cause ambiguous queries | `cn` is not guaranteed to be a unique key for all users | Use an appropriate RDN/identifier and a sufficiently strict filter |
| Rename leaves old `member` references stale | User DN changed while references were not updated | Review referential integrity policy and reference update workflow |
| Filter is correct but not all results are returned | Base, scope, ACL, size limit, or filter excludes entries | Check each component and server-side limits |

## 8. Practice with the Example Tree

Consider the DIT diagram in section 1 and `ContextSource.base = dc=example,dc=com`.

**Exercise 1.** What is the full DN of the `cn=Support` entry? What is the DN of its direct parent?

**Exercise 2.** To list groups located directly under `ou=Groups`, which relative search base and scope should you choose?

**Exercise 3.** If `uid=lan,ou=Engineering,ou=People,dc=example,dc=com` is added, will a query starting at `ou=People` with `ONELEVEL` evaluate Lan's entry? What needs to be changed?

**Exercise 4.** Suppose `cn=Developers` contains `member: uid=an,ou=People,dc=example,dc=com`. Does An's entry become a child of `cn=Developers`?

<details>
<summary>Suggested Answers</summary>

1. `cn=Support,ou=Groups,dc=example,dc=com`; its parent is `ou=Groups,dc=example,dc=com`.
2. Relative search base `ou=Groups`, scope `ONELEVEL` (combined with an appropriate filter to select group entries).
3. No. Lan is a descendant two levels below `ou=People`; use `SUBTREE` if you need to cover child OUs.
4. No. `member` is a DN reference between two branches; An's location remains `uid=an,ou=People,...`.

</details>

## 9. Key Takeaways

**The DIT defines location; the DN identifies the path; the schema governs the data; search base and scope determine the portion of the tree to query.** When working with Spring LDAP, always verify whether `ContextSource.base` is set before passing DNs to `LdapTemplate` or `LdapClient`.

From this foundation, you can continue learning LDAP filters, building safe queries, creating/modifying/deleting entries, and testing directory operations.

### References

- [RFC 4512 – LDAP: Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512.html): DIT model, naming context, entries, and Root DSE.
- [RFC 4514 – LDAP: String Representation of Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514.html): DN format, multi-valued RDNs, and escaping.
- [Spring LDAP – Configuration](https://docs.spring.io/spring-ldap/reference/configuration.html): how `ContextSource` applies the base DN.
- [Spring LDAP – Advanced LDAP Queries](https://docs.spring.io/spring-ldap/reference/query-builder-advanced.html): search base, scope, and filters.
- [Spring LDAP – `LdapNameBuilder` API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/support/LdapNameBuilder.html): how to build DNs in Java.
