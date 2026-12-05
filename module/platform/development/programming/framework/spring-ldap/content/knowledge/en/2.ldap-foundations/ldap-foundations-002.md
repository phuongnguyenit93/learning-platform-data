# Entry, Distinguished Name (DN), and Relative Distinguished Name (RDN)

When working with a directory service through **Spring LDAP**, most operations start with the question: *which entry needs to be read or updated, and where is that entry located in the LDAP tree?* The three concepts **entry**, **Distinguished Name (DN)**, and **Relative Distinguished Name (RDN)** answer that question precisely. Understanding them before using `LdapTemplate`, `LdapClient`, or Object-Directory Mapping (ODM) helps avoid common mistakes such as searching the wrong branch, name collisions, and creating entries in the wrong place.

After this lesson, you will be able to:

- Identify an LDAP entry, its attributes, and its relationship to the schema (`objectClass`).
- Read a DN from the entry up to its parent branches; determine the RDN and the parent entry's DN.
- Distinguish a full DN from a relative DN based on the `base` configured for Spring LDAP.
- Construct DNs safely from dynamic values, and understand the impact of renaming or moving an entry.

## 1. Entry: The Data Unit in an LDAP Directory

LDAP organizes data into a **Directory Information Tree (DIT)**, a tree where each node is an **entry**. An entry has:

1. **Distinguished Name (DN):** specifies the entry's position in the tree.
2. **Attribute set (attributes):** pairs of attribute names and one or more values, such as `cn`, `sn`, `uid`, `mail`.
3. **Object class (`objectClass`):** specifies the applicable schema rules, including required or allowed attributes.

For example, a user entry might contain:

| Component | Sample Value | Meaning |
| --- | --- | --- |
| `uid` | `lan` | User identifier in this entry. |
| `cn` | `Lan Nguyen` | Display name / common name. |
| `sn` | `Nguyen` | Surname; required attribute of the `person` class. |
| `mail` | `lan@example.org` | Email address. |
| `objectClass` | `inetOrgPerson` and parent classes | Schema constraints of the entry. |
| DN | `uid=lan,ou=people,dc=example,dc=org` | Distinguished name used to locate the entry in the DIT. |

Some attributes allow **multiple values**; for example, a person may have multiple `telephoneNumber` values. The schema and corresponding rules determine which attributes are allowed and what value formats are valid. Do not treat each entry as a row with fixed columns as in a relational database.

### LDIF Data Example

The LDIF snippet below describes two entries. Assume the root branch `dc=example,dc=org` already exists on the LDAP server:

```ldif
dn: ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people

dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Lan Nguyen
sn: Nguyen
mail: lan@example.org
```

In LDIF, the `dn:` line states **the entry's name**; it does not mean the server stores a regular user attribute named `dn`. The `objectClass`, `uid`, `cn`, `sn`, and `mail` lines describe the entry's attributes. The `uid=lan,...` entry resides under the `ou=people,...` entry; the parent branch must exist before adding a child entry.

## 2. DN: The Unique Identifying Path of an Entry

A **Distinguished Name (DN)** is a sequence of RDNs joined by commas, representing the entry's name from **the current node toward the root of the tree**.

```text
uid=lan,ou=people,dc=example,dc=org
│       │         │          │
│       │         │          └─ RDN at higher branch: dc=org
│       │         └──────────── RDN: dc=example
│       └────────────────────── RDN: ou=people
└────────────────────────────── RDN of the entry: uid=lan
```

The DN above describes the path:

```text
dc=example,dc=org
└── ou=people
    └── uid=lan
```

Common components:

| Symbol | Full Name | Typically Represents |
| --- | --- | --- |
| `dc` | Domain Component | A component of a domain name, e.g., `dc=example`. |
| `ou` | Organizational Unit | Unit or branch grouping entries, e.g., `ou=people`. |
| `o` | Organization | Organization name when used by the schema and DIT layout. |
| `cn` | Common Name | Common name, often used for people or groups. |
| `uid` | User ID | User identifier, often chosen as the naming attribute. |

These attributes are simply **common naming conventions**, not a rigid structure that every LDAP server must follow. For example, Active Directory often has user entries with RDNs of the form `cn=...`, whereas another directory might use `uid=...`.

**Uniqueness:** within the same directory tree, two existing entries cannot share the same DN. However, `uid=lan` can appear in two different branches:

```text
uid=lan,ou=employees,dc=example,dc=org
uid=lan,ou=contractors,dc=example,dc=org
```

These are two distinct DNs even though they share the same RDN `uid=lan`. Therefore, knowing only `uid` is not guaranteed to uniquely identify an entry across the entire directory. Equivalence when comparing attribute values also depends on the LDAP schema's matching rules; you should not rely solely on `String.equals` for comparing DN strings in Java.

## 3. RDN: An Entry's Name Relative to Its Parent Entry

A **Relative Distinguished Name (RDN)** is the name component used to distinguish an entry from other entries **with the same parent**. In a typical entry's DN, the entry's own RDN is at the **leftmost** position:

```text
DN:           uid=lan,ou=people,dc=example,dc=org
RDN:          uid=lan
Parent's DN:          ou=people,dc=example,dc=org
```

A simple RDN has the form `attributeType=attributeValue`, such as `uid=lan`, `ou=people`, or `cn=Lan Nguyen`. The attribute and value chosen for the RDN must conform to the schema and be present in the entry. Within the same parent branch, the RDN must distinguish child entries from one another.

An RDN **does not necessarily have only one** attribute–value pair. LDAP allows multi-valued RDNs; the pairs are joined with a `+` sign:

```text
cn=Lan Nguyen+uid=lan,ou=people,dc=example,dc=org
```

In this example, `cn=Lan Nguyen+uid=lan` is **one multi-valued RDN**, while `ou=people`, `dc=example`, and `dc=org` are the next three RDNs. The `+` sign does not create an additional level in the tree; the pairs inside a multi-valued RDN have no fixed semantic order. Both the corresponding `cn` and `uid` must exist in the entry, and this naming style must be accepted by the server.

### Quick Comparison of DN and RDN

| Criterion | DN | RDN |
| --- | --- | --- |
| Scope | Identifies the entry across the entire relevant DIT. | Distinguishes the entry among siblings under the same parent. |
| Structure | A sequence of RDNs from the entry up toward the root. | One or more `attribute=value` pairs. |
| Example | `uid=lan,ou=people,dc=example,dc=org` | `uid=lan` |
| When used | Reading, updating, deleting, binding, or locating an entry. | Determining local name, naming a child entry, renaming an entry. |

## 4. Three Easily Confused Concepts: DN, Base DN, and Bind DN

When accessing LDAP from a Spring application, the term **base DN** can appear in two contexts:

- **Naming base / search base:** the root branch used as the starting point for a search. For example, searching under `ou=people,dc=example,dc=org` will not automatically include users under `ou=contractors,dc=example,dc=org`.
- **ContextSource base:** the shared DN suffix configured in Spring LDAP, commonly `dc=example,dc=org`; many `LdapTemplate` APIs accept names **relative to this base**.

**Bind DN**, on the other hand, is the full name of the account used to authenticate against the server (for example, `uid=svc-reader,ou=service,dc=example,dc=org`). It represents the **connection identity**; it is not synonymous with the base DN or the DN of the entry being looked up.

Suppose the Spring LDAP configuration has base `dc=example,dc=org`:

| Purpose | DN |
| --- | --- |
| ContextSource base | `dc=example,dc=org` |
| Lan's full DN | `uid=lan,ou=people,dc=example,dc=org` |
| Relative name used for `LdapTemplate` | `uid=lan,ou=people` |
| Relative search base | `ou=people` |

In this case, if you pass `dc=example,dc=org` as well into an API that expects a relative name, the application may append the suffix twice and target the wrong DN. Verify which scope the API and `ContextSource` expect before passing a `Name` or string DN.

## 5. Reading and Building DNs Safely in Java and Spring LDAP

DNs have specific parsing and escaping rules. Avoid arbitrary string concatenation like `"uid=" + userInput + ",ou=people,..."`, especially when values come from user input.

### Using Standard JNDI Classes to Parse a DN

```java
import javax.naming.ldap.LdapName;
import javax.naming.ldap.Rdn;

LdapName fullDn = new LdapName(
    "uid=lan,ou=people,dc=example,dc=org"
);

// LdapName indexes RDNs from the root toward the entry.
Rdn entryRdn = fullDn.getRdn(fullDn.size() - 1);

System.out.println(entryRdn);          // uid=lan
System.out.println(entryRdn.getType()); // uid
System.out.println(entryRdn.getValue());// lan
```

Note: the DN string is displayed from **entry to root**, whereas `LdapName.getRdn(0)` is the **root-side** RDN. If you mix up this indexing convention, you may retrieve `dc=org` when you intended to get `uid=lan`.

### Using `LdapNameBuilder` to Build a DN from Dynamic Values

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

String userId = "lan"; // Could be user-supplied input

// Relative DN when ContextSource already has base dc=example,dc=org.
Name relativeDn = LdapNameBuilder.newInstance()
    .add("ou", "people")
    .add("uid", userId)
    .build();

System.out.println(relativeDn); // uid=lan,ou=people
```

`LdapNameBuilder` constructs the name from DN components and handles escaping of RDN values. If `userId` contains special characters, the builder prevents that value from unexpectedly turning into another RDN or another tree level.

For example, suppose an entry has an actual `cn` value of `Nguyen, Lan` (containing a comma). When representing the DN as text according to RFC 4514 syntax, the comma inside the **value** must be escaped:

```text
cn=Nguyen\, Lan,ou=people,dc=example,dc=org
```

Here `Nguyen, Lan` is **one `cn` value**, not two RDNs. Other characters requiring special handling include `+`, `"`, `\`, `<`, `>`, `;`, `=`, leading/trailing spaces, and a leading `#`. When building DNs in code, prefer `Name`/`Rdn` APIs rather than writing custom character-replacement helpers.

### Using Relative Names with `LdapTemplate`

The example below assumes a Spring Boot application configured with LDAP base `dc=example,dc=org` and an available `ldapTemplate` bean:

```yaml
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: uid=svc-reader,ou=service,dc=example,dc=org
    password: ${LDAP_BIND_PASSWORD}
```

```java
import javax.naming.Name;
import javax.naming.directory.Attributes;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

// Inside a service with an injected LdapTemplate:
Name relativeDn = LdapNameBuilder.newInstance()
    .add("ou", "people")
    .add("uid", "lan")
    .build();

String displayName = ldapTemplate.lookup(
    relativeDn,
    (AttributesMapper<String>) attrs ->
        (String) attrs.get("cn").get()
);
```

`lookup` locates **a single entry by DN**. A missing entry at that DN typically causes an LDAP exception translated by Spring; the example above also assumes the `cn` attribute is present per the schema. Reading the password from an environment variable is only for configuration illustration; in real deployments, use proper secrets management and TLS certificate verification.

When the **DN is unknown** and only `uid` is known, search within a branch instead of guessing the DN structure:

```java
import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;

String userInput = "lan";

LdapQuery query = LdapQueryBuilder.query()
    .base("ou=people")
    .where("uid").is(userInput);

List<String> names = ldapTemplate.search(
    query,
    (AttributesMapper<String>) attrs ->
        (String) attrs.get("cn").get()
);
```

`LdapQueryBuilder` builds an **LDAP search filter** from data values, whereas `LdapNameBuilder` builds a **DN**. The two string formats have different escaping rules: **do not** use a DN-escaping function to build a filter, or vice versa. `search` may return 0, 1, or many entries depending on scope and data; `lookup` targets one specific DN.

## 6. Renaming RDNs, Changing DNs, and Moving Entries

A DN reflects an entry's **location and name**. Therefore, certain operations change the entry's identifying location:

| Operation | Before | After | Consequence |
| --- | --- | --- | --- |
| Edit non-naming attribute | `uid=lan,ou=people,...` | DN unchanged | For example, updating `mail`; the entry's position does not change. |
| Rename RDN | `uid=lan,ou=people,...` | `uid=lan2,ou=people,...` | Renames the entry within the same parent branch. |
| Move parent branch | `uid=lan,ou=people,...` | `uid=lan,ou=contractors,...` | The DN changes because the entry is moved to another branch. |

In the LDAP protocol, the **Modify DN** operation is used to rename an RDN and, when supported by the server, change the parent branch. Whether the old RDN value is kept or removed depends on the `deleteOldRDN` option and server rules. If the entry has child entries, renaming or moving the parent entry also changes the **full DNs of its child entries**. Hence, you should not treat a DN as a permanent immutable identifier stored long-term across all systems.

When designing a user management service, keep updating `cn`/`mail` separate from changing the `uid=...` RDN. Changing a naming attribute may require a rename operation and checking server constraints; do not assume `modifyAttributes` automatically updates the DN.

## 7. Common Errors and How to Handle Them

| Situation | Typical Cause | Resolution |
| --- | --- | --- |
| `NameNotFoundException` or entry not found | Wrong DN, wrong branch, or duplicated `base`. | Verify the full DN, `ContextSource` base, and relative name passed to the API. |
| Adding an entry fails because parent is missing | `ou=people,...` does not exist yet. | Create or verify the parent entry first, and ensure permission to add children. |
| Name split incorrectly when containing commas/plus signs | Directly concatenating dynamic values into a DN string. | Use `LdapNameBuilder` or `Rdn`/`LdapName`. |
| `EntryAlreadyExists` / duplicate name | An entry with the same DN or same RDN under the same parent already exists. | Choose a different naming value or check existence before adding. |
| Entry violates schema | Missing `objectClass`, `sn`, `cn`, or invalid naming attribute. | Check `objectClass` rules and required attributes. |
| Multiple people found with the same `uid` | Search scope covers multiple branches; `uid` is not guaranteed globally unique across the DIT. | Narrow the search base or add identifying criteria. |

Two important safety rules when accepting user input:

1. **DNs and filters use two different syntaxes.** Use dedicated APIs to handle dynamic values; never concatenate untrusted input into strings.
2. **A valid DN does not imply access is allowed.** The server must still enforce LDAP permissions, TLS, and appropriate authentication policies. Users should only be allowed to operate on branches permitted by the application.

## 8. Self-Check with a Scenario

Given the DN:

```text
cn=Dev Team,ou=groups,ou=engineering,dc=example,dc=org
```

Identify the entry's name, its parent's name, and the parent entry's DN before checking the solution:

- **Entry:** has the full DN above, typically representing a group if its schema is a group class.
- **RDN:** `cn=Dev Team`.
- **Parent's DN:** `ou=groups,ou=engineering,dc=example,dc=org`.
- **If Spring LDAP has base `dc=example,dc=org`:** the group's relative DN is `cn=Dev Team,ou=groups,ou=engineering`.
- **If the group is moved to `ou=teams,ou=engineering,...`:** the new DN becomes `cn=Dev Team,ou=teams,ou=engineering,dc=example,dc=org`, assuming the target branch exists and the server allows the move.

Key point to remember when writing Spring LDAP code: an **entry** is the unit of data, an **RDN** is the local name under a parent, a **DN** is the full path from the entry up to the root, and the `ContextSource` **base** determines the suffix the application can omit when passing names. Understanding this relationship helps you choose correctly between `lookup` by DN, `search` by branch, and entry rename operations.
