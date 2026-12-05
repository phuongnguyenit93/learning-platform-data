# Distinguishing tree structure from business relationships between LDAP entries

In an LDAP directory, every entry resides at **one location in the directory tree** and has a **Distinguished Name (DN)** identifying that location. However, which department an employee belongs to, whom they report to, which groups grant them access, or which resources they own **does not necessarily match the tree's parent–child relationships**.

For example, employee Lan is stored under the `ou=engineering` branch, has manager Minh located under `ou=hr`, and is also a member of two groups, `engineering-access` and `release-approvers`. Thus, the tree describes **the organizational placement of entries**, whereas attributes such as `manager`, `member`, and `owner` describe **business relationships between entries**.

This lesson belongs to the **Directory Model** chapter of `SPRING_DATA_LDAP`. The goal is to build a sound understanding of the LDAP data model before using Spring Data LDAP repositories and `LdapTemplate` to map entries to Java, query by DN/filter, update memberships, and protect directory data.

## 1. Learning objectives

After completing this lesson, you will be able to:

- Distinguish the **Directory Information Tree (DIT)** structure from business relationships stored as reference attributes.
- Identify the roles of `DN`, `RDN`, parent DN, and search base in an LDAP tree.
- Explain why an entry under `ou=engineering` does not automatically belong to the `engineering-access` group and why `manager` cannot be inferred from an OU branch.
- Distinguish `member`, `uniqueMember`, `memberUid`, `memberOf`, `manager`, and `owner`, along with their schema/LDAP server constraints.
- Use `LdapTemplate` to query both kinds of relationships: searching by **subtree** and searching by **DN reference values**.
- Understand the risks when renaming/moving/deleting entries: DNs change, yet reference relationships are not automatically repaired by default.
- Analyze referential integrity, nested group relationships, ACLs, searching, and consistency.
- Design integration tests to prove correct behavior for both tree structure and business relationships.

## 2. Two structural layers to view separately

Picture the same directory through two lenses.

**Lens A – Tree structure:** each entry has a single position attached to exactly one parent entry (except the root entry of a naming context).

```text
dc=example,dc=org
├── ou=people
│   ├── ou=engineering
│   │   ├── uid=lan
│   │   └── uid=hoa
│   └── ou=hr
│       └── uid=minh
└── ou=groups
    ├── cn=engineering-access
    └── cn=release-approvers
```

**Lens B – Business relationships:** an entry can reference an entry in another branch, multiple groups can point to the same person, or a person can link to a manager.

```mermaid
flowchart LR
    L["Lan<br/>uid=lan"] -->|"manager"| M["Minh<br/>uid=minh"]
    H["Hoa<br/>uid=hoa"] -->|"manager"| M
    G1["engineering-access<br/>group"] -->|"member"| L
    G1 -->|"member"| H
    G2["release-approvers<br/>group"] -->|"member"| L
    G2 -->|"member"| M
```

The second diagram does not show parent–child entry placement; it shows **links stored as attributes** within entry contents.

| Question | Appropriate structural layer | Data typically used |
|---|---|---|
| Which branch is Lan's entry in? | **LDAP tree** | DN, RDN, parent DN |
| Find entries under `ou=engineering`? | **LDAP tree** | Search base + scope |
| Whom does Lan report to? | **Business relationship** | `manager` on Lan's entry |
| Which groups include Lan? | **Business relationship** | `member` on group entries |
| Who is the group's owner? | **Business relationship** | `owner` if permitted by the schema |
| Does Lan have access to the release system? | **Business/authorization rules** | Groups, ACLs, policies of the consuming system |

**Remember:** residing under an OU does not mean being a member of a group, and sharing the same manager does not mean having the same permissions. Applications must interpret each type of data properly.

## 3. Tree structure: DIT, DN, RDN, and parent

### 3.1. What is the DIT?

The **Directory Information Tree (DIT)** is the hierarchical structure used to organize LDAP entries. Each entry has a `Distinguished Name` tied to its position within a naming context.

Example full DN of Lan:

```text
uid=lan,ou=engineering,ou=people,dc=example,dc=org
```

Breakdown:

| Component | Value | Meaning |
|---|---|---|
| Entry's `RDN` | `uid=lan` | Relative name distinguishing the entry from siblings under the same parent |
| Parent DN | `ou=engineering,ou=people,dc=example,dc=org` | Immediate parent entry |
| Naming context | `dc=example,dc=org` | Root configured in the example |
| Full DN | `uid=lan,ou=engineering,ou=people,dc=example,dc=org` | Current position/identity of the entry in the tree |

A DN is read from **the most specific RDN component on the left** to the root components on the right. Each RDN can contain multiple attribute-value assertions (multi-valued RDN), so you should not parse DNs manually with `split(",")`.

### 3.2. Parent does not mean "direct manager"

Lan's entry has parent `ou=engineering` because that is where Lan's entry is stored. The parent is an **organizational unit entry**, not employee Minh. Direct reporting relationships must come from a business attribute such as `manager`, if the schema and data use it.

Conversely, Minh's entry under `ou=hr` can still be the manager of Lan and Hoa under `ou=engineering`. There is no universal LDAP rule forcing a manager to reside in the same OU branch as their direct reports.

### 3.3. Do not infer directory-wide uniqueness from an RDN

`uid=lan` must be unique among **sibling RDNs under the same parent** so that two entries do not share the same DN. However, you can have:

```text
uid=lan,ou=engineering,ou=people,dc=example,dc=org
uid=lan,ou=contractors,ou=people,dc=example,dc=org
```

These are **two distinct DNs**. Therefore, `uid` is not implicitly a unique key across the entire directory. When an API `findByUid("lan")` is expected to return one person, organizational constraints or an appropriate base/scope must rule out duplicate matches.

### 3.4. Not every "directory" is an org chart

A DIT may be organized by department, location, tenancy, entry type, or any structure chosen by administrators. The name `ou=engineering` does not guarantee that the employee actually works in engineering; it is merely the stored location and attribute value. Organizational rules must be verified against the schema and business policy.

**An LDAP tree is a naming space**, not necessarily an organizational chart or permission graph.

## 4. An LDIF fixture illustrating both layers

The following entries use the `inetOrgPerson` schema for people and `groupOfNames` for groups. This is a learning fixture containing no real employee data.

```ldif
dn: dc=example,dc=org
objectClass: top
objectClass: domain
dc: example

dn: ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people

dn: ou=engineering,ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: engineering

dn: ou=hr,ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: hr

dn: ou=groups,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: groups

dn: uid=minh,ou=hr,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: minh
cn: Minh Tran
sn: Tran
mail: minh@example.org

dn: uid=lan,ou=engineering,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Lan Nguyen
sn: Nguyen
mail: lan@example.org
manager: uid=minh,ou=hr,ou=people,dc=example,dc=org

dn: uid=hoa,ou=engineering,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: hoa
cn: Hoa Le
sn: Le
mail: hoa@example.org
manager: uid=minh,ou=hr,ou=people,dc=example,dc=org

dn: cn=engineering-access,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: engineering-access
description: Engineering application access
member: uid=lan,ou=engineering,ou=people,dc=example,dc=org
member: uid=hoa,ou=engineering,ou=people,dc=example,dc=org

dn: cn=release-approvers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: release-approvers
description: Release approvers
member: uid=lan,ou=engineering,ou=people,dc=example,dc=org
member: uid=minh,ou=hr,ou=people,dc=example,dc=org
```

Looking at the data reveals four distinct facts:

1. **Lan and Hoa share the same parent OU** because both sit under `ou=engineering,ou=people`.
2. **Lan and Hoa share the same manager Minh** because their entries carry a `manager` attribute pointing to Minh's DN in the `hr` branch.
3. **Lan belongs to two groups** because Lan's DN appears in `member` on both group entries.
4. **Minh is not under the engineering OU**, yet still participates in `release-approvers`; membership does not require entries to reside in the same subtree.

In real environments, the schema may not permit the exact same attributes or classes as this fixture. In particular, directory products may use `user`, `group`, `posixGroup`, or enterprise schemas instead of `inetOrgPerson`/`groupOfNames`. Always check the actual schema before applying.

## 5. Business relationships represented by attributes

LDAP has no concept of foreign-key tables and JOIN operations like an RDBMS. Relationships between entries are commonly modeled through **attributes containing identifiers of other entries**, or through directory-specific mechanisms.

| Attribute / relationship type | Located on which entry? | Typical value | Meaning |
|---|---|---|---|
| `manager` | Person entry | Manager's DN | Direct manager in the business model |
| `member` | `groupOfNames` / supporting group entry | One or more DNs | Direct member of the group |
| `uniqueMember` | `groupOfUniqueNames` | Name and Optional UID | Member under the corresponding group schema |
| `memberUid` | `posixGroup` | Username/UID as string | Member under the POSIX model, **not a DN** |
| `owner` | Entry supporting the attribute | Owner's DN | Principal designated as owner |
| `seeAlso` | Entry supporting the attribute | Related entry's DN | Reference link with business/documentation meaning |
| `memberOf` | Some directories/extensions | Group's DN | Reverse membership link, usually server-maintained |

Key distinctions:

- `member`, `manager`, `owner`, and `seeAlso` can store **DNs**, yet they do not turn the referenced entry into a **child** of the entry holding the attribute.
- `memberUid` of `posixGroup` is typically a **UID string**, so you cannot pass it to a DN parser.
- Attributes storing DNs do not automatically guarantee that the target entry exists, is accessible, or matches the business model.
- Relationships can be **one-to-many** or **many-to-many**, extending beyond the naming tree shape.

### 5.1. One-to-many: manager and employees

In the fixture, both Lan and Hoa have:

```text
manager: uid=minh,ou=hr,ou=people,dc=example,dc=org
```

To find "employees reporting directly to Minh", the application can search for person entries whose `manager` equals Minh's DN. You **cannot** merely look for direct child entries of Minh's entry, because Minh's entry is not above Lan or Hoa in the DIT.

The difference between the two questions:

- "Employees **placed** in the engineering OU" → search by **search base + scope**.
- "Employees **reporting to Minh**" → search by **filter `manager=<MinhDN>`**, using a base broad enough to cover anyone who may report to Minh.

Any policy distinguishing "direct manager" from "multi-level manager" must be defined by the application. The filter `(manager=<MinhDN>)` checks only **one direct link**, and does not recursively traverse a multi-step manager chain by default.

### 5.2. Many-to-many: group membership

A person can appear in `member` of multiple groups. A group can hold multiple `member` values. This resembles a **many-to-many** relationship in relational modeling, stored **on the group side**.

Example:

```text
cn=engineering-access:
    member = [LanDN, HoaDN]

cn=release-approvers:
    member = [LanDN, MinhDN]
```

There is no requirement that Lan's entry reside under `ou=groups`. Instead, group entries in `ou=groups` simply hold reference values pointing to person entries in `ou=people`.

### 5.3. Relationships are not necessarily security identities

`manager`, `owner`, or `member` are business data. Systems can use them as inputs for authorization, yet **attribute values alone should not be treated as automatic security policy**. The LDAP server still enforces ACLs on LDAP operations; an application using group lists for authorization must explicitly define how groups are read, how nested groups are handled, caching, and when permissions take effect.

## 6. Tree structure does not equal business relationships

Below are **invalid** conclusions drawn solely by looking at the LDAP tree.

| Wrong conclusion | Reason | How to retrieve the right data |
|---|---|---|
| "Lan is under `ou=engineering`, so Lan belongs to `engineering-access`." | OUs and groups are different kinds of entries. | Check `member` or the configured membership mechanism. |
| "Minh is the manager because Minh's entry is in a parent branch." | Parent DN describes placement, not reporting hierarchy. | Read `manager` or the management relationship per the actual schema. |
| "Entries under the same OU share the same permissions." | Permissions come from ACLs and authorization policies. | Check actual groups, roles, and ACLs. |
| "Lan belongs to only one group because an entry has only one parent." | An entry has one tree position yet can have many reference relationships. | Search for all groups with `member=LanDN`. |
| "Moving Lan to a new OU automatically removes her from old groups." | Moving changes the DN; updating links is a separate concern. | Check referential-integrity behavior and membership state. |
| "Searching the `ou=people` subtree finds all relationships between people." | A subtree search scans entries at that location; it does not follow DN links. | Query relationship attributes or perform multi-step lookups. |
| "Reading `memberOf` computes all effective permissions." | `memberOf` may be absent or omit nested/primary groups depending on the server. | Verify group/ACL policies and directory specifics. |

**Key point:** a DN describes an entry's path in the tree; business relationships are **logical edges** typically expressed via attribute values.

## 7. How does tree structure affect LDAP searches?

An LDAP search has at least three core components: **base DN**, **search scope**, and **filter**. The first two select **the tree region**, and the last selects **matching entries** within that region.

### 7.1. Search scope

With base `ou=engineering,ou=people,dc=example,dc=org`:

| Scope | Entries considered | Effect on fixture |
|---|---|---|
| `OBJECT` | Only the base entry | Only the `engineering` OU entry |
| `ONELEVEL` | Direct child entries of the base | Lan, Hoa |
| `SUBTREE` | The base and all entries in its subtree | `engineering` OU, Lan, Hoa, and deeper branches if any |

Although Lan and Hoa have `manager` pointing to Minh in the `hr` OU, a `SUBTREE` search under `engineering` **does not cross over into the `hr` OU**. Tree search does not mean "follow all references."

### 7.2. Searching by placement vs. searching by relationship

These two queries have different scopes and meanings:

```text
Base:   ou=engineering,ou=people,dc=example,dc=org
Scope:  SUBTREE
Filter: (objectClass=inetOrgPerson)
-> All people located inside the engineering OU tree
```

```text
Base:   ou=people,dc=example,dc=org
Scope:  SUBTREE
Filter: (manager=uid=minh,ou=hr,ou=people,dc=example,dc=org)
-> Person entries whose manager points directly to Minh
```

The second query does not "walk Minh's subordinate tree"; it finds person entries whose `manager` attribute contains Minh's DN. You must pick a base broad enough to cover all employees who might report to Minh; searching only `ou=engineering` would miss people in other OUs.

### 7.3. Base relative to ContextSource

Suppose Spring Boot is configured with:

```yaml
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: uid=svc-directory,ou=service-accounts,dc=example,dc=org
    password: ${LDAP_BIND_PASSWORD}
```

When using Spring LDAP's `LdapTemplate` with a `ContextSource` whose base is `dc=example,dc=org`, a query:

```java
query().base("ou=engineering,ou=people")
```

targets the physical branch:

```text
ou=engineering,ou=people,dc=example,dc=org
```

Do not repeat `dc=example,dc=org` in the search base when `ContextSource` already applies that base. Conversely, values of **`manager` or `member` attributes** in the fixture usually store **full DNs**. The two DN contexts use different reference frames.

## 8. Spring Data LDAP: mapping placement and link attributes

Spring Data LDAP provides `LdapRepository` and LDAP object-directory mapping (ODM) to map entries to Java objects. For a person:

```java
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

    @Attribute(name = "manager")
    private String managerDn;

    // No-arg constructor and accessors omitted.
}
```

Meaning:

- `@Id private Name dn` is the **entry's identifying DN**, used for tree-location operations.
- `@Entry(base="ou=people")` defines the mapping branch for person entries within the configured `ContextSource`.
- `@Attribute(name="manager")` is an **attribute value** of the entry; Spring LDAP does not automatically perform a relational JOIN to replace `managerDn` with a `PersonEntry` object.
- Using `String` for `managerDn` simplifies the example. In real designs, you can convert it to `LdapName`/`Name` in the service layer and validate malformed data.

**Do not confuse `dn` with `managerDn`**: the first DN is the identity/location of **the current entry**; the second DN is a link from **the current entry** to another entry.

Repository:

```java
import java.util.List;
import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository
        extends LdapRepository<PersonEntry> {

    List<PersonEntry> findByUid(String uid);
}
```

The example uses `List` because `uid` is not guaranteed unique across all LDAP branches. If your enterprise guarantees `uid` uniqueness within the repository scope, you may choose a tighter return type, but enforce that constraint in tests and data policies.

### 8.1. Why does ODM not automatically hydrate an "object graph"?

In relational ORM, relationships can use `@ManyToOne`/`@ManyToMany` backed by database foreign keys. LDAP ODM primarily maps **entries and attributes**. It does not automatically infer that:

- `manager=MinhDN` should fetch Minh's entry as well.
- A group's `member` is a joined collection of `PersonEntry` objects.
- `memberOf` is a reverse attribute always synchronized by the server.
- Deleting a `PersonEntry` should automatically delete all `member` links on other groups.

This is a **directory model with DNs and attributes**, not a relational ORM. To build an object graph in Java, the application must define lookups, caching, cycle detection, and access checks.

## 9. Querying business relationships with LdapTemplate

`LdapTemplate` is helpful when you need explicit control over base/scope/filter. Using the fixture from section 4, assume the `ContextSource` base is `dc=example,dc=org`.

### 9.1. Finding people by tree position

```java
import java.util.List;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.SearchScope;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

public class DirectoryPersonSearch {

    private final LdapTemplate ldap;

    public DirectoryPersonSearch(LdapTemplate ldap) {
        this.ldap = ldap;
    }

    public List<String> peopleInEngineering() {
        return ldap.search(
            query().base("ou=engineering,ou=people")
                   .searchScope(SearchScope.SUBTREE)
                   .where("objectClass").is("inetOrgPerson"),
            (AttributesMapper<String>) attrs ->
                attrs.get("uid").get().toString()
        );
    }
}
```

The expected results are `lan` and `hoa`. This is a **search by tree location**, without needing to know managers or groups.

### 9.2. Finding people who share manager Minh

```java
import java.util.List;
import javax.naming.Name;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.SearchScope;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

public class ReportingRelationSearch {

    private final LdapTemplate ldap;

    public ReportingRelationSearch(LdapTemplate ldap) {
        this.ldap = ldap;
    }

    public List<String> directReportsOf(Name managerFullDn) {
        return ldap.search(
            query().base("ou=people")
                   .searchScope(SearchScope.SUBTREE)
                   .where("objectClass").is("inetOrgPerson")
                   .and("manager").is(managerFullDn.toString()),
            (AttributesMapper<String>) attrs ->
                attrs.get("uid").get().toString()
        );
    }
}
```

With `managerFullDn` equal to `uid=minh,ou=hr,ou=people,dc=example,dc=org`, the direct results are Lan and Hoa. The LDAP server evaluates the condition using the **matching rule** assigned by the schema to the `manager` attribute. This is not a "fetch Minh object" call or a JOIN.

### 9.3. Finding groups containing a member DN

```java
import java.util.List;
import javax.naming.Name;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.SearchScope;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

public class GroupRelationSearch {

    private final LdapTemplate ldap;

    public GroupRelationSearch(LdapTemplate ldap) {
        this.ldap = ldap;
    }

    public List<String> directGroupsOf(Name memberFullDn) {
        return ldap.search(
            query().base("ou=groups")
                   .searchScope(SearchScope.SUBTREE)
                   .where("objectClass").is("groupOfNames")
                   .and("member").is(memberFullDn.toString()),
            (AttributesMapper<String>) attrs ->
                attrs.get("cn").get().toString()
        );
    }
}
```

The input is Lan's full DN. Against the fixture, the returned group names are:

```text
engineering-access
release-approvers
```

**Important properties:**

1. The directory searches **group entries** under `ou=groups`.
2. The filter checks whether `member` on **each group** contains LanDN.
3. Lan **does not need to reside under `ou=groups`**; Lan's location does not affect how the server selects group entries via the search base.
4. This finds **direct membership**; it does not automatically expand nested groups or inherited permissions in the application.

`LdapQueryBuilder` builds conditions using a fixed attribute and parameterized input, avoiding dangerous filter string concatenation. Never take an arbitrary DN from a request and turn it into permission to query or modify groups without authentication and authorization.

### 9.4. A single LDAP search is not implicitly a JOIN

When returning Minh's details, Lan's details, and the group list together, an application typically needs **multiple searches**:

```mermaid
flowchart TD
    A["Receive Lan's DN"] --> B["Lookup Lan's entry"]
    B --> C["Read manager DN attribute"]
    C --> D["Lookup Minh's entry by DN"]
    B --> E["Search groups where member = LanDN"]
    D --> F["Combine DTO results in application"]
    E --> F
```

This pattern resembles traversing a **relationship graph**, implemented via multiple LDAP operations. There is no standard SQL JOIN across LDAP directories. Authorization, missing target entries, and N+1 search cost must be handled by the application.

## 10. Using syntactically valid DNs when working with relationships

Values of `manager` or `member` are usually full DNs. DNs containing special characters must be encoded properly according to DN syntax (RFC 4514), never concatenated manually:

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

Name managerFullDn = LdapNameBuilder
    .newInstance("ou=hr,ou=people,dc=example,dc=org")
    .add("uid", "minh")
    .build();

Name personFullDn = LdapNameBuilder
    .newInstance("ou=engineering,ou=people,dc=example,dc=org")
    .add("uid", "lan")
    .build();
```

`LdapNameBuilder` prevents syntax errors with commas, plus signs, and special characters in RDN values. However:

- **DN escaping differs from LDAP filter escaping**. When passing a DN into a filter, use `LdapQueryBuilder` with `.is(value)` or value-binding APIs so the filter is encoded properly.
- **A syntactically valid DN does not prove the target entry exists**. Perform an actual lookup when business logic requires verification.
- **A DN is a positional identifier**. When renaming/moving an entry, its DN string can change.
- **DNs in `member`/`manager` must match the schema**. If the directory uses `memberUid`, you cannot pass a DN as a `memberUid` value.

Never use client input as a raw filter, base DN, or arbitrary RDN without validation, allowlisting, and access control checks.

## 11. Move or rename: the tree changes, do the relationships stay valid?

This is a critical difference between the LDAP tree and business links.

Initially:

```text
LanDN = uid=lan,ou=engineering,ou=people,dc=example,dc=org
```

After Lan transfers departments, the entry may be renamed/moved:

```text
New LanDN = uid=lan,ou=operations,ou=people,dc=example,dc=org
```

The tree changed: the parent DN is different. Yet groups may still hold `member` values with **the old LanDN**, and other entries may still hold `manager`, `owner`, or `seeAlso` pointing to the old DN.

```mermaid
flowchart LR
    G["Group engineering-access"] -->|"member points to old DN"| OLD["uid=lan,ou=engineering,..."]
    NEW["Actual Lan entry<br/>uid=lan,ou=operations,..."]
    OLD -. "Entry moved" .-> NEW
```

Some directories offer a **referential integrity plugin/overlay** or automatic link maintenance that updates reference attributes when a DN changes or an entry is deleted. However, **standard LDAP does not guarantee that every server and every schema automatically updates all business links**.

### 11.1. Consequences if links are not updated

- Searching for groups by **the new LanDN** may miss `engineering-access` even though the group still stores the old LanDN.
- Other entries with `manager=old LanDN` may point to a DN that no longer exists.
- Authorization services relying on group DN links may miscompute membership.
- Caches storing the old DN may return stale results after the move.

### 11.2. Planning a safe change

Before renaming/moving a referenced entry:

1. Identify reference attributes such as `member`, `manager`, `owner`, and `seeAlso` in the schema and data policy.
2. Check whether the LDAP product provides **referential integrity** or link maintenance, which attributes it covers, and how it behaves on move/delete.
3. Locate entries linking to the old DN across all authorized naming contexts and regions.
4. Execute the rename/move via an authorized workflow, verifying ACLs and server support.
5. Inspect and update references if the system does not maintain them automatically, avoiding lost updates from concurrent writers.
6. Refresh application caches/indexes and run post-change **reconciliation**.

**Do not rely on a single search** to conclude no references remain: links may exist in another naming context, in attributes unreadable due to ACLs, or on an unsynchronized replica.

### 11.3. Deleting an entry poses the same issue

If Lan is deleted from the tree, `member` or `manager` values containing LanDN are not necessarily removed. Having a DN-syntax attribute in the schema does not imply a **foreign key constraint** requiring the target entry to exist.

Therefore, establish clear policies:

- Remove links before or after deleting the entry?
- Retain historical audit records elsewhere?
- Allow temporarily dangling references?
- Handle eventual consistency across nodes/replicas?

Enforcement mechanisms depend on the directory and application; no single rule fits every system.

## 12. memberOf, nested groups, and reverse links

### 12.1. Why shouldn't you always rely on memberOf?

Many systems expose a `memberOf` attribute on person entries, for example:

```text
dn: uid=lan,ou=engineering,ou=people,dc=example,dc=org
memberOf: cn=engineering-access,ou=groups,dc=example,dc=org
memberOf: cn=release-approvers,ou=groups,dc=example,dc=org
```

However, `memberOf` is **not a mandatory attribute guaranteed to exist and stay synchronized in every LDAP directory**. Depending on the product, it may be a virtual/backlink attribute or generated by a plugin/overlay. Some systems (such as Active Directory) have exceptions for the *primary group* or specialized membership handling.

Thus, searching `(memberOf=<GroupDN>)` is reliable only after verifying that the directory genuinely supports the attribute, how it is updated, its ACLs, and its interpretation scope.

### 12.2. Nested groups are not nested OUs

LDAP can allow a **group** DN to appear inside another group's `member` attribute if the schema/directory policy permits:

```text
group A:
    member: cn=group-B,ou=groups,dc=example,dc=org
```

This is a **group-contains-group relationship**. It is completely different from nested OUs in the DIT:

```text
ou=division
  └── ou=team
```

When a user is a member of group B, whether they count as a member of group A depends on the system's membership expansion mechanism: the server, plugin, or authorization service may or may not support it. A standard LDAP search for `(member=<UserDN>)` finds only **direct links**, not the transitive closure of the graph.

Some directories support specific matching rules or mechanisms for recursive membership lookup; verify them explicitly and never assume Spring Data LDAP computes nested groups automatically.

### 12.3. Reverse relationships are not automatically two consistent records

If a group has `member=LanDN`, you cannot assume Lan's entry has `memberOf=GroupDN`. Even when both are present, identify the **source of truth** and synchronization mechanism. Applications should not write bidirectionally to server-managed or read-only attributes.

## 13. Modifying membership: update the relationship, not the parent

When adding Lan to `release-approvers`, you do not move Lan's entry into `ou=groups`. You modify the **multi-valued attribute** on the group entry:

```text
Modify:
  target DN = cn=release-approvers,ou=groups,dc=example,dc=org
  operation = add
  attribute = member
  value = uid=lan,ou=engineering,ou=people,dc=example,dc=org
```

To remove Lan from the group, `delete` that specific `member` value. With Spring LDAP:

```java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

import org.springframework.ldap.core.LdapTemplate;

public class GroupMembershipWriter {

    private final LdapTemplate ldap;

    public GroupMembershipWriter(LdapTemplate ldap) {
        this.ldap = ldap;
    }

    public void addMember(
            Name groupRelativeDn, Name memberFullDn) {
        modify(groupRelativeDn, DirContext.ADD_ATTRIBUTE, memberFullDn);
    }

    public void removeMember(
            Name groupRelativeDn, Name memberFullDn) {
        modify(groupRelativeDn, DirContext.REMOVE_ATTRIBUTE, memberFullDn);
    }

    private void modify(Name groupRelativeDn,
                        int operation,
                        Name memberFullDn) {
        ModificationItem change = new ModificationItem(
            operation,
            new BasicAttribute("member", memberFullDn.toString())
        );
        ldap.modifyAttributes(
            groupRelativeDn, new ModificationItem[] {change}
        );
    }
}
```

Important caveats to understand:

- `ADD_ATTRIBUTE` adds a specific value; `REMOVE_ATTRIBUTE` with a specific value removes only that value rather than deleting the entire attribute.
- `REPLACE_ATTRIBUTE` can overwrite the entire `member` set; if multiple writers update from stale snapshots, **lost updates** easily occur.
- `groupOfNames` requires at least one `member`. Removing the last value may be rejected by the server due to schema rules.
- Two writers concurrently adding/removing the same DN may encounter duplicate-value or missing-value errors. Define whether the API means "apply delta" or "converge to target state."
- An LDAP Modify request is atomic over **a single entry**; updating a group and renaming a person span multiple entries/requests and do not share an automatic ACID transaction.

**Authorization note:** the bind account must have permission to modify the target group attribute, and the API caller must be authorized to manage that group. Being able to look up a member DN does not imply permission to grant membership.

## 14. ACLs and security: placement is not enough to determine access

In real directories, search results and business relationships can be affected by:

- **Bind identity**: the lookup service account or logged-in user.
- **LDAP ACLs**: which entries and attributes the account may read/write.
- **Base and search scope**: which regions are included in the query.
- **Schema**: which attributes are allowed and which matching rules apply.
- **TLS**: LDAPS/StartTLS protecting directory data and bind credentials in transit.
- **Application authorization policy**: who is allowed to view reporting hierarchies, security groups, or member lists.

A few scenarios:

| Scenario | Correct interpretation |
|---|---|
| Lan is in the `engineering` OU | Indicates only entry placement; does not prove access to engineering systems. |
| Lan appears in a group's `member` | Direct membership link exists; granting access depends on the consuming application. |
| Search does not return `manager` | It may not be stored or the account lacks read permission; do not conclude Lan has no manager. |
| Searching `ou=groups` returns empty | Could be wrong base/filter, insufficient ACLs, or genuinely no matching groups. |
| An account can edit `cn` but not `member` | ACLs can grant different permissions per attribute. |
| Bind succeeds yet links do not show up | Check ACLs, matching rules, schema, replication, and caching. |

Never concatenate request filter values directly to search groups by member; use a query builder or parameters escaped per RFC 4515. Never log passwords, sensitive HR data, or full security group rosters.

## 15. Performance: tree queries and graph queries have different costs

A search under `ou=engineering` can cleanly bound a DIT region. When querying business relationships, however:

- Finding all groups with `member=LanDN` must scan/search the authorized groups branch; ensure appropriate attribute indexing per directory characteristics.
- Finding all multi-level reports under Minh requires multi-hop traversal over `manager`, or a server-specific feature if available.
- Resolving permissions across nested groups can encounter **cycles**; maintain a visited set and depth limit if the application traverses them itself.
- Building a "complete profile" may require looking up the person, manager, owners, and groups, causing **N+1 LDAP requests** if not designed carefully.
- Directories may enforce limits on entry count, time, depth, read permissions, and multi-valued attribute returns.
- Read replicas can lag behind membership updates; read-after-write results may differ across nodes.

**Do not assume the number of entries returned equals the number of existing relationships** if you use a `countLimit` or the directory truncates results at a size limit. Multi-valued data also has no guaranteed logical ordering: never depend on the order `member` values appear in results.

## 16. Integration testing to prove both relationship types

Mocking repositories or `LdapTemplate` only verifies which Java methods were called; it does not prove the LDAP server executes the expected search base/scope/filter or DN matching rules. Use a real test directory populated with the section 4 fixture, or equivalent data.

### 16.1. Test case matrix

| Case | Base / filter / data | Expectation |
|---|---|---|
| Engineering subtree | Base `ou=engineering,ou=people`; `SUBTREE`; `objectClass=inetOrgPerson` | Lan and Hoa |
| HR branch only | Base `ou=hr,ou=people`; `SUBTREE` | Minh, not Lan |
| Lan's manager | Lookup Lan, read `manager` | MinhDN in the `hr` OU |
| Direct reports to Minh | Base `ou=people`; filter `manager=MinhDN` | Lan and Hoa |
| Groups containing Lan | Base `ou=groups`; filter `member=LanDN` | `engineering-access` and `release-approvers` |
| Groups containing Minh | Filter `member=MinhDN` | `release-approvers` |
| Groups containing Hoa | Filter `member=HoaDN` | `engineering-access` |
| Search for Lan under `ou=groups` by `uid` | Search groups subtree | No person entry for Lan |
| Remove `member=LanDN` from one group | LDAP Modify on group | Only target membership changes; Lan's DN is unchanged |
| Rename/move Lan | New DN in tree | Verify link maintenance mechanism or detect stale reference |
| Account unable to read `member` | Restricted ACL | Result reflects actual permissions; do not claim group is empty |

### 16.2. Illustrative Java test

Suppose the Spring Boot application has `GroupRelationSearch` from section 9, and profile `ldap-test` points to a directory loaded with the fixture. To inject that service, declare it as a Spring bean in test configuration or add the appropriate annotation.

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import javax.naming.Name;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.test.context.ActiveProfiles;

@SpringBootTest
@ActiveProfiles("ldap-test")
class DirectoryRelationshipsIT {

    @Autowired
    private GroupRelationSearch groupSearch;

    @Autowired
    private ReportingRelationSearch reportingSearch;

    @Autowired
    private DirectoryPersonSearch personSearch;

    @Test
    void treePlacementAndMembershipAreIndependent() {
        assertThat(personSearch.peopleInEngineering())
            .containsExactlyInAnyOrder("lan", "hoa");

        Name lan = LdapNameBuilder
            .newInstance("ou=engineering,ou=people,dc=example,dc=org")
            .add("uid", "lan")
            .build();

        assertThat(groupSearch.directGroupsOf(lan))
            .containsExactlyInAnyOrder(
                "engineering-access",
                "release-approvers"
            );
    }

    @Test
    void managerMayBeInAnotherBranch() {
        Name minh = LdapNameBuilder
            .newInstance("ou=hr,ou=people,dc=example,dc=org")
            .add("uid", "minh")
            .build();

        assertThat(reportingSearch.directReportsOf(minh))
            .containsExactlyInAnyOrder("lan", "hoa");
    }
}
```

This is an integration test: it requires a real directory or embedded server, a bind account with required read permissions, a schema accepting the fixture, and properly wired beans. Never use a production directory to create, delete, or rename test entries.

### 16.3. Isolate data when testing move/rename

Tests that move Lan must create **dedicated test entries and groups** and clean them up afterward. Never test renames on shared fixtures used by other tests, as that can make membership assertions flaky. If the server has a referential integrity plugin, verify exactly which attributes are updated and whether updates are synchronous or asynchronous.

## 17. Common misconceptions

**"LDAP is a tree, so every relationship must also be a tree."** False. Only the naming space has a DIT structure; `member` or `manager` links can form many-to-many graphs or cross different branches.

**"The `engineering` OU equals the `engineering-access` group."** False. An OU is an entry storage location; a group is an entry with membership attributes.

**"A person's `manager` is their parent DN."** False. `manager` is a business attribute holding a reference DN; a person's parent DN is typically an OU.

**"`@Id` is a foreign key to the manager."** False. `@Id` maps the entry's own DN. `manager` must be mapped separately as an attribute.

**"If a group has `member`, the user definitely has `memberOf`."** False. `memberOf` depends on the server or extension; it does not always exist or reflect complete membership.

**"Moving a person to another OU automatically updates all groups."** Not guaranteed in general. You must check how the directory maintains DN references and handle stale links.

**"A subtree search under an OU follows `manager`/`member`."** False. Search scope follows DIT placement, while filters evaluate data on entries within that scope.

**"A syntactically valid DN means the referenced object definitely exists."** False. DN-valued attributes are not server-enforced foreign keys by default.

**"Finding the group proves the user is authorized."** Incomplete. Effective access also depends on server/application ACLs, nested groups, caching, and the policies of the consuming system.

## 18. Practice exercises

### Exercise 1 – Tree or relationship?

Using the fixture in section 4, identify:

1. The parent DN of Lan and Hoa.
2. The DN of Lan's manager.
3. The groups where Lan is a direct `member`.
4. Why Minh is listed in `release-approvers` despite residing under the `hr` OU.
5. Whether moving Lan to `ou=operations` automatically stops Minh from being Lan's manager, and which attribute should be inspected.

### Exercise 2 – Choosing the right search base

The application has `spring.ldap.base: dc=example,dc=org`. Write the base and filter for two requirements:

- List people in the `engineering` subtree.
- Find all employees reporting to Minh, even if they are in other departments.

Explain why choosing the `engineering` base for the second requirement could miss data.

### Exercise 3 – Finding direct membership

Starting from Lan's DN, use `LdapQueryBuilder` to find `groupOfNames` groups with `member=LanDN`. Explain why the result does not mean "every group from which Lan indirectly inherits permissions."

### Exercise 4 – Comparing schemas

A directory uses `posixGroup` with `memberUid=lan` instead of `groupOfNames` with `member=LanDN`. Which parts of the Java model and filter must change? Why is using `LdapNameBuilder` inappropriate for `memberUid`?

### Exercise 5 – Handling rename/move

Lan moves from the `engineering` OU to the `operations` OU, changing her DN. Design a workflow to inspect group `member`, person `manager`, and other references. What must be done if the server lacks referential integrity or has lagging replicas?

### Exercise 6 – Verifying data with integration tests

Write tests verifying:

- `SUBTREE` under `engineering` contains Lan and Hoa.
- Filter `manager=MinhDN` under `people` returns Lan and Hoa.
- Filter `member=LanDN` under `groups` returns two groups.
- Deleting a group link does not move Lan's entry in the tree.
- An account without permission to read `member` cannot be used to conclude a group is empty.

## 19. Summary and references

**The LDAP tree (DIT) answers "where is the entry located?"** via DN, RDN, and parent–child relationships. **Business relationships answer "which entries does this entry relate to and in what role?"** via attributes such as `manager`, `member`, `owner`, or directory link mechanisms. A single person has only one DN location at a given time, yet can appear in multiple groups and hold relationships spanning many OUs.

In Spring Data LDAP, `@Id` maps an entry's DN, while `@Attribute` fields map attribute values, **including reference DNs**. `LdapTemplate` lets you combine **search base/scope** to query by tree placement with **filters on reference attributes** to query relationships. Do not confuse the two query types, do not assume LDAP maintains foreign keys or `memberOf` automatically, and verify the impact of renames/moves/ACLs/TLS with integration tests against a real directory.

Foundational references:

- [RFC 4512 – LDAP Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512)
- [RFC 4514 – LDAP Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514)
- [RFC 4515 – LDAP Search Filters](https://www.rfc-editor.org/rfc/rfc4515)
- [RFC 4519 – LDAP Schema for User Applications](https://www.rfc-editor.org/rfc/rfc4519)
- [Spring LDAP – Reference](https://docs.spring.io/spring-ldap/reference/)
- [Spring Data LDAP – Reference](https://docs.spring.io/spring-data/ldap/reference/)
