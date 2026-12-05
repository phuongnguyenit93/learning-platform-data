# Leaf Entries, Container Entries, and Branches in the DIT

In LDAP, data is organized into a **Directory Information Tree** (**DIT**). To use Spring LDAP properly, you need to distinguish between entries at the end of a branch, entries used as containers for other entries, and the branches connecting entries together. These concepts govern how you construct DNs, choose search scopes, create entries, move entries, and handle delete operations.

This lesson belongs to the **LDAP Foundations** section of Spring LDAP. We will use a staff directory as a running example, and then connect it to safe querying with `LdapTemplate`, `LdapClient`, and result mapping in a Java application.

## 1. What Is a DIT?

The DIT represents **entries** in a parent–child structure. Each entry has a **Distinguished Name (DN)** identifying its location in the tree, along with a set of *attributes* constrained by the schema.

Suppose an organization has the naming context `dc=example,dc=org`:

~~~text
dc=example,dc=org
├── ou=people
│   ├── ou=engineering
│   │   ├── uid=an
│   │   └── uid=binh
│   ├── ou=sales
│   │   └── uid=chi
│   └── ou=trainees
└── ou=groups
    └── cn=developers
~~~

In the diagram, each line represents an **entry**; indentation shows the parent–child relationship. Notations like `ou=`, `uid=`, and `cn=` are merely the **Relative Distinguished Name (RDN)** of the entry at that level, not the full DN.

For example, the full DN of employee An is:

~~~text
uid=an,ou=engineering,ou=people,dc=example,dc=org
~~~

| Concept | In the Example | Meaning |
| --- | --- | --- |
| Entry | `uid=an` | A node containing LDAP attributes |
| RDN | `uid=an` | Name component distinguishing an entry from siblings with the same parent |
| DN | `uid=an,ou=engineering,ou=people,dc=example,dc=org` | Name identifying the entry's position in the DIT |
| Parent | `ou=engineering,ou=people,dc=example,dc=org` | An's direct parent entry |
| Sibling | `uid=binh,...` | An entry sharing the same parent as An |
| Ancestor | `ou=people,...` | An ancestor entry located above An |
| Descendant | `uid=an,...` when viewed from `ou=people,...` | An entry located beneath a chosen root entry |
| Naming context | `dc=example,dc=org` | Namespace advertised and served by the LDAP server |

**Note:** `dc=example,dc=org` is the root of the naming context in this example, not necessarily the only root of every directory on the server. An LDAP server can serve multiple distinct naming contexts.

### Reading a DN from Right to Left

In a DN, RDNs are written from the specific entry toward its ancestors, separated by commas:

~~~text
uid=an,ou=engineering,ou=people,dc=example,dc=org
│      │              │         └─────────────── example root
│      │              └───────────────────────── OU people
│      └──────────────────────────────────────── OU engineering
└─────────────────────────────────────────────── user entry An
~~~

To find an entry's parent, drop the **leftmost RDN** from the DN. To construct a DN for a child entry, prepend a new RDN to the **left** of the parent's DN.

For instance, `uid=an,...` and `uid=binh,...` both reside under `ou=engineering,...` even though their `uid` values differ. DNs must be treated as structured names rather than concatenated arbitrarily: commas, equal signs, leading/trailing spaces, or special characters in RDN values must be escaped according to LDAP rules.

## 2. Leaf Entry: An Entry at the End of a Branch

A **leaf entry** is an entry that currently **has no direct child entries**. In the diagram above, `uid=an`, `uid=binh`, `uid=chi`, and `cn=developers` are leaf entries.

Example user entry:

~~~ldif
dn: uid=an,ou=engineering,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an
cn: Nguyen Van An
sn: Nguyen
mail: an@example.org
~~~

This entry carries data for a user; in the illustrative DIT, it has no child entries yet. Attributes such as `cn`, `sn`, and `mail` are **data on the entry**, not child nodes of the entry.

Key points to remember:

- **Leaf is a tree-structure state at the time of observation.** There is no universal standard LDAP `objectClass` named "leaf" across all directories.
- Entries typically used as leaves can be users, devices, groups, roles, or application entries; the data type alone does not determine whether it has children.
- You cannot conclude with certainty that an entry is a leaf solely because its RDN starts with `uid=` or `cn=`.
- Whether an entry is permitted to have children depends on the schema, the server's DIT content rules, ACLs, and server implementation.

Even `ou=trainees` in the example **is currently a leaf** because there are no trainees beneath it yet, even though this OU was created to hold entries in the future.

## 3. Container Entry: An Entry Used to Organize Child Entries

A **container entry** is an entry serving as an organizational location under which other entries are placed. In typical LDAP models, `organizationalUnit` (OU) entries are commonly used as containers for departments or administrative groups.

For example:

~~~ldif
dn: ou=engineering,ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: engineering
description: Engineering department staff
~~~

The `engineering` OU currently holds two user entries. Each user's DN expresses the parent–child relationship with that OU; the application does not need a separate attribute on the OU to list all children.

| Entry | Intended Role | Has Children in Diagram? | Is Currently a Leaf? |
| --- | --- | --- | --- |
| `dc=example,dc=org` | Naming context root | Yes | No |
| `ou=people` | People container | Yes | No |
| `ou=engineering` | Engineering department container | Yes | No |
| `ou=trainees` | Planned container for trainees | No | **Yes** |
| `uid=an` | User entry | No | **Yes** |
| `cn=developers` | Group entry | No | **Yes** |

Thus, **container** describes a design role or ability to organize entries, while **leaf** describes the fact that an entry currently has no children. The two concepts are not mutually exclusive: an empty container can simultaneously be a leaf.

Do not equate "container" with a single `objectClass`:

- `organizationalUnit` is the standard `objectClass` commonly used to build OUs.
- `domain` with the `dc` attribute can serve as the root of a naming structure.
- In **Active Directory**, `container` is also the name of a specific `objectClass`; that is a distinct schema concept to distinguish from "container" in the general DIT-organization sense.
- Which entry types can be placed beneath a container depends on the schema, DIT structure rules, ACLs, and LDAP server policies. Having an OU does not mean every `objectClass` can be created arbitrarily beneath it.

## 4. Branch: Subtrees of the DIT and Ancestor Relationships

In a DIT, a **branch** commonly refers to a portion of the tree starting at an entry and including the entries below it. When people say "branch entry", they typically mean an entry that has children, sitting above one or more leaves. "Branch" is a structural perspective, not inherently a mandatory LDAP `objectClass`.

Example subtree rooted at `ou=engineering,ou=people,dc=example,dc=org`:

~~~text
ou=engineering,ou=people,dc=example,dc=org
├── uid=an,ou=engineering,ou=people,dc=example,dc=org
└── uid=binh,ou=engineering,ou=people,dc=example,dc=org
~~~

This can be described as:

- **The `ou=people` branch:** includes `ou=people` itself and all OUs and users beneath it.
- **The `ou=engineering` branch:** includes `ou=engineering` together with the two users An and Binh.
- **Path from root to An:** `dc=example,dc=org` → `ou=people` → `ou=engineering` → `uid=an`.
- **Sibling branches:** `ou=people` and `ou=groups` are siblings sharing the parent `dc=example,dc=org`.

Distinguish **tree position** from **logical relationships** between entries. An LDAP group can reference members located in another branch:

~~~ldif
dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: developers
member: uid=an,ou=engineering,ou=people,dc=example,dc=org
~~~

The `member` attribute holds a referenced DN; **it does not turn `uid=an` into a child of `cn=developers`**. An's DN remains under the `ou=people` branch. LDAP group membership and LDAP DIT containment are two distinct kinds of relationships.

Because a DN describes position, moving a user from `ou=engineering` to `ou=sales` changes their DN. References in groups, configurations, or external systems may need updating; whether references are maintained automatically depends on the server and integration mechanisms.

## 5. Search Scope: Searching at One Entry, One Level, or an Entire Branch

Understanding the DIT is especially important when querying LDAP. A search operation has a **base DN** (starting point), a **filter** (condition), and a **scope** (search depth).

The three common scopes in JNDI and LDAP:

| Scope | JNDI Name | Evaluated Range |
| --- | --- | --- |
| **Base object** | `SearchControls.OBJECT_SCOPE` | Only the entry at the base DN |
| **One level** | `SearchControls.ONELEVEL_SCOPE` | Only direct child entries of the base; excludes the base itself |
| **Subtree** | `SearchControls.SUBTREE_SCOPE` | The base and all descendants at any depth |

Choosing base `ou=people,dc=example,dc=org` with filter `(objectClass=*)`, assuming all entries in the example are readable:

| Scope | Entries Evaluated |
| --- | --- |
| Base object | `ou=people` |
| One level | `ou=engineering`, `ou=sales`, `ou=trainees` |
| Subtree | `ou=people`, the three child OUs, and the three users An, Binh, Chi |

If you keep base `ou=people,...` but use filter `(objectClass=inetOrgPerson)`:

| Scope | Entries Matching Filter |
| --- | --- |
| Base object | None, because `ou=people` is not an `inetOrgPerson` |
| One level | None, because all three direct children are OUs |
| Subtree | An, Binh, and Chi |

This is a common reason an application finds data with a subtree query yet receives an empty list with one-level scope: the target entry sits deeper than one level, even though the filter is completely valid.

### Practical Example with `LdapTemplate`

In the example below, `ContextSource` is already configured with base `dc=example,dc=org`. Therefore, `ou=people` passed to `LdapTemplate` is a DN **relative to the configured base**:

~~~java
import java.util.List;
import javax.naming.directory.SearchControls;
import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.LdapTemplate;

public class PeopleDirectory {
    private final LdapTemplate ldapTemplate;

    public PeopleDirectory(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findDirectChildDns() {
        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.ONELEVEL_SCOPE);

        return ldapTemplate.search(
                "ou=people",
                "(objectClass=*)",
                controls,
                (ContextMapper<String>) ctx -> ctx.getDn().toString());
    }

    public List<String> findPeopleInAllNestedOus() {
        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.SUBTREE_SCOPE);

        return ldapTemplate.search(
                "ou=people",
                "(objectClass=inetOrgPerson)",
                controls,
                (ContextMapper<String>) ctx -> ctx.getDn().toString());
    }
}
~~~

The first method finds only direct child entries under `ou=people`. The second method finds users across all nested OUs beneath it. `ContextMapper` is used because the example focuses on DNs; if you only need names or emails, you can switch to `AttributesMapper`. DN values returned by the mapper should be interpreted according to `ContextSource`/Spring LDAP's relative DN convention when stored or reused.

Actual results may be fewer than shown in the diagram due to ACLs, server limits, aliases/referrals, or additional filters. Do not assume the actual entry count is always fixed.

### Base DN vs. Search Base

Two layers of base are easily confused:

- **`ContextSource` base**: e.g., `dc=example,dc=org`, defines the root relative to which the application operates.
- **Per-query base**: e.g., `ou=engineering,ou=people`, identifies the specific branch to search.

If `ContextSource` already uses `dc=example,dc=org`, do not pass the full `ou=engineering,ou=people,dc=example,dc=org` into an argument that is processed relative to the base. Check the specific convention of the API in use to avoid duplicating the DN suffix.

When filters include user-supplied values, use `LdapQueryBuilder` or the corresponding filter-escaping API rather than concatenating LDAP filter strings from input. DN escaping rules and filter escaping rules **are different**; never use one type of escaping in place of the other.

## 6. Creating Entries: Why Must the Parent Exist?

LDAP typically requires the parent entry to already exist before adding a child entry. For example, to create:

~~~text
uid=lan,ou=trainees,ou=people,dc=example,dc=org
~~~

`ou=trainees,ou=people,dc=example,dc=org` must already exist, and the operating account must have permission to add entries at that location. If the parent is missing, the server typically returns an error such as `noSuchObject`; if permissions are lacking, the server may return `insufficientAccessRights`.

A typical entry-creation sequence:

1. Verify the naming context and base DN of `ContextSource`.
2. Identify the parent OU; if a new OU is needed, create it under an existing parent first.
3. Choose the RDN for the new entry (e.g., `uid=lan`) and construct a syntactically valid DN.
4. Prepare the `objectClass` values and attributes required by the schema (e.g., `cn`, `sn` for a corresponding user object).
5. Call `LdapTemplate.bind(...)` or the equivalent API chosen by the project; handle schema errors, duplicate DNs, and insufficient permissions.

When building DNs from input data, use a builder that understands DN syntax:

~~~java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

String uid = "lan"; // Could come from validated input data.
Name relativeDn = LdapNameBuilder.newInstance("ou=trainees,ou=people")
        .add("uid", uid)
        .build();

// Result relative to ContextSource base:
// uid=lan,ou=trainees,ou=people
~~~

This handles special characters in RDN values according to DN syntax rules instead of writing `"uid=" + uid + ",ou=trainees,ou=people"`. It does not replace data validation, schema checks, or write authorization checks.

## 7. Deleting and Moving: Impact of the Leaf/Branch Structure

### Deleting a Leaf

For instance, if `uid=chi,ou=sales,...` has no children, the server may allow deleting the entry with `LdapTemplate.unbind(...)` when the account has permission. Deletion must still follow business policies, such as checking group references.

### Deleting a Container That Has Children

Suppose `ou=engineering` currently contains An and Binh. Directly deleting `ou=engineering` is normally **invalid** because the entry still has subordinates; the server may return LDAP result code `notAllowedOnNonLeaf (66)`.

Options to evaluate before acting on real data:

- Delete or move valid child entries in bottom-up order, and only then delete the OU.
- If the system provides a *subtree delete* utility, carefully check server support, permissions, and scope, as this is not a safe assumption across all servers.
- For real data, create a backup and check the impact on referenced DNs before modifying structure.

**There is no "deleting an OU automatically wipes all children" property in standard LDAP entry deletion.** This is an important difference from what many expect from file folders or relational databases with cascade deletes.

### Renaming or Moving Branches

Changing an RDN or moving an entry is commonly called *Modify DN* in the LDAP protocol. For example, moving `uid=an` from `ou=engineering` to `ou=sales`:

~~~text
Before:
uid=an,ou=engineering,ou=people,dc=example,dc=org

After:
uid=an,ou=sales,ou=people,dc=example,dc=org
~~~

The data inside the entry may stay the same, but **its DN has changed**. If group entries have `member` attributes storing the old DN, the application must know whether the server maintains references automatically. Never assume every LDAP server updates referencing relationships when an entry is moved. Moving an entry that has children also depends on server support and constraints.

## 8. Designing DIT Branches for Real Applications

Suppose an application manages personnel, authorization groups, and service accounts. One possible layout is:

~~~text
dc=example,dc=org
├── ou=people
│   ├── ou=engineering
│   └── ou=sales
├── ou=groups
│   ├── cn=developers
│   └── cn=hr-readers
└── ou=services
    └── uid=app-reader
~~~

This model helps partition searches and permissions by branch. However, choosing an OU structure should be based on data, organizational policies, and rate of change: placing users inside department OUs means their DNs can change when they transfer departments. If DNs are stored long-term in multiple places, design an appropriate reference-update mechanism.

| Design Decision | Consequence |
| --- | --- |
| Separating `ou=people` from `ou=services` | Simplifies configuring separate search scopes and permissions for service accounts |
| Separating groups into `ou=groups` | DIT expresses group management location while membership is modeled via references |
| Nesting multiple department OUs | Clear hierarchy, but user searches must account for `SUBTREE_SCOPE` |
| Placing all users directly under `ou=people` | Simpler one-level queries, though harder to mirror org units if branching is needed |
| Changing an entry's OU or RDN | May invalidate DNs stored in applications or groups |

Spring LDAP lets you separate these concerns across layers: `ContextSource` holds server and base configuration; `LdapTemplate`/`LdapClient` executes queries by DN, filter, and scope; `AttributesMapper`, `ContextMapper`, or ODM transforms entries into Java models. **Object mapping does not alter the DIT**: mapping an entry to a Java object does not make one entry a parent or child of another.

When testing against a real server, use LDAPS or StartTLS with certificate verification, a least-privilege bind account, and appropriate timeouts and pooling. An overly broad subtree query can hurt performance or hit server result limits. Narrow the search base, choose a sufficiently specific filter, request only needed attributes, and check result size/paging according to server capabilities.

## 9. Practice Identifying Leaves, Containers, and Branches

Given the DIT in section 1. Try answering before checking the hints:

1. What is the parent DN of `uid=binh,ou=engineering,ou=people,dc=example,dc=org`?
2. Is `ou=trainees` a leaf entry, a container entry, or both?
3. Searching under base `ou=people` with `ONELEVEL_SCOPE` and filter `(objectClass=inetOrgPerson)` returns how many entries?
4. Switching to `SUBTREE_SCOPE` while keeping the filter from question 3 returns how many entries in the diagram?
5. Why is `cn=developers` not An's parent even though it has a `member` attribute pointing to An?
6. Can `ou=engineering` be deleted with a regular single-entry delete operation while An and Binh still exist under that branch?

**Reference Answers:**

| Question | Answer | Explanation |
| --- | --- | --- |
| 1 | `ou=engineering,ou=people,dc=example,dc=org` | Drop the leftmost RDN `uid=binh` |
| 2 | Both | Created to contain entries; currently has no children so it is also a leaf |
| 3 | 0 | Direct children of `ou=people` are all OUs |
| 4 | 3 | An, Binh, and Chi sit deeper beneath child OUs |
| 5 | `member` is a reference | Parentage is determined by DN structure, not by reference attributes |
| 6 | Typically no | The entry has subordinates; children must be handled first or a supported, controlled subtree-delete mechanism used |

### Self-Check with Spring LDAP

On a test LDAP server, create an equivalent data tree (or read an existing tree you have permission to access). Write two queries with the same base `ou=people` and the same filter `(objectClass=inetOrgPerson)`, differing only by one-level vs. subtree scope. Compare the difference in results, then change the base to `ou=engineering,ou=people`. When results do not match expectations, inspect the relative DN, actual entry location, scope, filter, schema, and ACLs in order; **do not use administrative privileges to mask configuration or query bugs**.

## 10. Takeaways

- **DIT** is the LDAP entry tree identified by DNs; parent–child relationships are expressed through DN structure.
- A **leaf entry** currently has no child entries. A **container entry** serves to hold or organize other entries; an empty container can also be a leaf.
- A **branch** is a subtree portion of the tree, not the name of a mandatory `objectClass`.
- Reference attributes such as `member` represent logical relationships without changing entry positions in the DIT.
- **Search scope** determines whether to search only the base, one level of children, or the entire subtree; filters only evaluate entries within that range.
- Adding, deleting, renaming RDNs, and moving entries depend on parent existence, schema, ACLs, and LDAP server behavior. Before operating, verify the exact DN, scope, and impact of the change.
