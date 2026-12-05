# Avoiding the Assumption That All Servers Share the Same Group Schema

## Lesson Objectives

In **SPRING_DATA_LDAP**, applications frequently need to read and modify relationships between users and groups for authorization, access provisioning, or directory synchronization. However, LDAP has no single group schema used by every server. One directory may represent groups using **groupOfNames**, **groupOfUniqueNames**, or **posixGroup**, whereas Active Directory uses the **group** objectClass and its own attributes.

These models differ in:

- Which attribute stores members: **member**, **uniqueMember**, or **memberUid**.
- Whether member values are DNs or usernames.
- Required attributes when creating a group and whether empty groups are permitted.
- How the server represents reverse membership such as **memberOf**.
- How nested groups, primary groups, and effective membership are handled.
- ACL rules, matching rules, and operations when adding or removing members.

This lesson belongs to the **Users and Groups** chapter and focuses on inspecting the group schema of the connected server and designing applications that are not coupled to a single model. You will review common schemas, Spring LDAP ODM mappings, **LdapTemplate** operations, and structuring dedicated adapters per directory type.

After this lesson, you will be able to:

- Distinguish **groupOfNames**, **groupOfUniqueNames**, **posixGroup**, and Active Directory **group**.
- Recognize whether members are stored as DNs or usernames.
- Verify MUST/MAY attributes, syntax, objectClass, and ACLs before writing CRUD code.
- Distinguish direct membership, nested membership, and effective membership.
- Understand the limitations of **memberOf**, primary groups, and server-specific matching rules.
- Create separate ODM entities/repositories per schema.
- Use **LdapTemplate.modifyAttributes** to add/remove members on the right attribute.
- Design domain services and adapters so business logic is not tightly coupled to a vendor.
- Write integration tests against each supported LDAP server type.

## 1. Why Can't You Assume All LDAP Groups Are Identical?

An application might start with an entry like:

~~~ldif
dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: developers
member: uid=an,ou=people,dc=example,dc=org
member: uid=binh,ou=people,dc=example,dc=org
~~~

In this model, members are stored in the **member** attribute as DNs. Yet a Unix/POSIX directory might store:

~~~ldif
dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: posixGroup
cn: developers
gidNumber: 2201
memberUid: an
memberUid: binh
~~~

Both entries carry the same business meaning—"the developers group consists of An and Binh"—yet their data structures differ. If an application always searches **member**, it will miss members of **posixGroup**. If it writes a DN into **memberUid**, the server may reject it or store semantically wrong data.

Active Directory has its own model too: groups use **member** to reference member DNs, **memberOf** is a directory-managed backlink, and the primary group is represented by **primaryGroupID** on the user. Certain recursive membership queries use Microsoft-specific matching rules.

**No single Group entity can automatically represent every schema accurately without explicit adapters and policies.**

## 2. Four Common Group Models

| Model | Membership attribute | Member values | Notes |
| --- | --- | --- | --- |
| **groupOfNames** | member | DN | Common standard schema; `cn` and at least one `member` are MUST |
| **groupOfUniqueNames** | uniqueMember | DN or NameAndOptionalUID | `cn` and `uniqueMember` are MUST |
| **posixGroup** | memberUid | String username/uid | `cn` and `gidNumber` are MUST |
| **Active Directory group** | member | DN | Includes `groupType`, `memberOf`, `primaryGroupID`, and AD-specific semantics |

Optional attributes and extended schemas vary by server. Treat this table as an initial identification map, not a replacement for the directory's actual schema.

### 2.1. groupOfNames

`groupOfNames` is defined in the standard LDAP schema. Example:

~~~ldif
dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: developers
description: Backend development team
member: uid=an,ou=people,dc=example,dc=org
member: uid=binh,ou=people,dc=example,dc=org
~~~

Characteristics:

- **cn** is the group name.
- **member** holds DNs of member entries.
- **member** is a multi-valued attribute.
- Under the standard schema, **cn** and **member** are MUST.
- Because **member** is required, a group with zero members cannot be represented as a valid `groupOfNames` entry under the standard schema.

When adding a member, the application must resolve the username to a DN before writing. When a user is moved or renamed, referenced DNs may need updating; never assume every server automatically rewrites all custom references.

### 2.2. groupOfUniqueNames

Example:

~~~ldif
dn: cn=reviewers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfUniqueNames
cn: reviewers
uniqueMember: uid=an,ou=people,dc=example,dc=org
uniqueMember: uid=binh,ou=people,dc=example,dc=org
~~~

Characteristics:

- Members are stored in **uniqueMember**.
- Values follow the **NameAndOptionalUID** schema syntax; commonly DNs, though the syntax also permits an optional UID component.
- **cn** and **uniqueMember** are MUST.
- If the application supports only plain DN values, confirm the directory data does not use the optional UID part.

Do not swap `uniqueMember` for `member` merely because both reference DNs. Attribute names and syntaxes are schema-defined; the server enforces the exact attribute type.

### 2.3. posixGroup

Example:

~~~ldif
dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: posixGroup
cn: developers
gidNumber: 2201
memberUid: an
memberUid: binh
~~~

Characteristics:

- **gidNumber** is the POSIX group identifier.
- **memberUid** stores string usernames/uids, not DNs.
- **cn** and **gidNumber** are MUST under the common POSIX group schema; **memberUid** is MAY.
- A group can omit `memberUid` and remain valid if the server/schema permits, unlike `groupOfNames`'s MUST `member`.

Because `memberUid` stores only usernames, changing a username can leave stale references. Applications need a group-membership sync policy when accounts are renamed.

### 2.4. Active Directory Group

Active Directory uses the **group** objectClass. An entry typically has a structure like:

~~~ldif
dn: CN=Developers,OU=Groups,DC=corp,DC=example
objectClass: top
objectClass: group
cn: Developers
sAMAccountName: Developers
groupType: -2147483646
member: CN=An Tran,OU=People,DC=corp,DC=example
member: CN=Binh Le,OU=People,DC=corp,DC=example
~~~

Key details:

- **member** is a linked attribute holding member DNs.
- **memberOf** is a directory-managed backlink; applications should not write it directly.
- **groupType** encodes AD group kind and scope/security semantics.
- **sAMAccountName**, **objectSid**, **objectGUID**, and other attributes may be needed for Windows integration.
- **primaryGroupID** resides on the user and represents the primary group via RID; the primary group is not stored as an ordinary value inside `member`.
- Nested groups and transitive membership follow dedicated rules; effective membership cannot be inferred from a single `memberOf` read.

The `groupType` value in the LDIF is just an example for one specific group type. Never hardcode this number for all groups; read and interpret scope/security bits per AD policy.

This is a vendor-specific model. Never leak `groupType`, `primaryGroupID`, or AD matching rules into OpenLDAP/POSIX adapters.

## 3. Where Do the Diagrams Differ?

~~~mermaid
flowchart TD
    G["Group entry"]
    G --> N["groupOfNames"]
    G --> U["groupOfUniqueNames"]
    G --> P["posixGroup"]
    G --> A["Active Directory group"]
    N --> M["member: DN"]
    U --> UM["uniqueMember: NameAndOptionalUID"]
    P --> MU["memberUid: username"]
    A --> AM["member: DN"]
    A --> MO["memberOf: backlink"]
    A --> PG["primaryGroupID: on user"]
~~~

Clearly separate **what is stored on the group entry**, **what is computed or maintained by the server**, and **what belongs to the account model**. These concepts are often lumped into a single `members` field in applications, breaking whenever the server changes.

## 4. Inspect the Directory Schema Before Mapping

Never infer a schema from a product name or a single sample entry. Inspect the running server, naming contexts, schema, and permissions of the bind identity.

### 4.1. Discovering the Root DSE

The Root DSE provides information about the directory server and supported naming contexts. Example using `ldapsearch`:

~~~bash
ldapsearch -H ldaps://ldap.example.org:636 -x -b "" -s base "(objectClass=*)" namingContexts subschemaSubentry supportedLDAPVersion
~~~

This command illustrates querying the Root DSE; authentication methods and returned attributes depend on the server. Never pass real passwords on the command line, as process lists, shell history, or logs may record them.

### 4.2. Reading the Subschema

If the server returns `subschemaSubentry`, query that DN for `objectClasses` and `attributeTypes`:

~~~bash
ldapsearch -H ldaps://ldap.example.org:636 -x -b "cn=subschema" -s base "(objectClass=subschema)" objectClasses attributeTypes
~~~

`cn=subschema` is only a common example DN; use the exact `subschemaSubentry` value returned by the server. Schema discovery and read permissions differ across directories.

When reading the schema, inspect:

- **NAME/OID:** name and identifier of the objectClass/attribute.
- **SUP:** parent objectClass from which it inherits.
- **STRUCTURAL/AUXILIARY/ABSTRACT:** objectClass kind.
- **MUST/MAY:** required and optional attributes.
- **SYNTAX:** LDAP data type.
- **SINGLE-VALUE:** whether the attribute holds only one value or multiple values.
- **NO-USER-MODIFICATION/USAGE:** whether the attribute is server-managed or user-modifiable.
- **Matching rule:** how values are compared and filtered.

### 4.3. Schema in Active Directory

Active Directory has its own schema partition. The Root DSE normally exposes `schemaNamingContext`; schema objects hold class/attribute definitions. Beyond the schema, read Microsoft's documentation for `group`, `groupType`, `member`, `memberOf`, `primaryGroupID`, and matching rules. Never use OpenLDAP schema output to assume AD shares identical semantics.

### 4.4. Build a Compatibility Matrix Before Coding

| Check | Question to answer |
| --- | --- |
| Group objectClass | Does the server use `groupOfNames`, `groupOfUniqueNames`, `posixGroup`, or `group`? |
| Member attribute | `member`, `uniqueMember`, or `memberUid`? |
| Member value syntax | DN, `NameAndOptionalUID`, or username? |
| Empty groups | Does the schema permit groups without members? |
| Reverse membership | Does `memberOf` exist? Which server/overlay maintains it? |
| Nested groups | Supported? Which search returns direct vs. transitive members? |
| Primary group | Is there a separate concept like AD `primaryGroupID`? |
| Rename | Which DN references does the server update automatically? |
| ACLs | Where can the bind identity read, add, or remove members? |
| Vendor extensions | Are custom matching rules/controls required in the adapter? |

Do not start mapping until every question affecting your use cases has an answer.

## 5. Mapping Each Schema Separately with Spring LDAP ODM

Avoid creating one entity and renaming attributes dynamically via arbitrary runtime config when schemas have different semantics. Create explicit mapping classes per entry type, then select repositories/adapters based on directory configuration.

When using ODM, every `objectClass` present on an entry must be declared in `@Entry` for the entry to match the entity. If the server or provisioning system adds auxiliary objectClasses, update the mapping after verifying the schema; do not omit a class simply because the application does not map fields from it.

### 5.1. Entity for groupOfNames

~~~java
package org.example.directory.ldap.openldap;

import java.util.Set;
import javax.naming.Name;

import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=groups",
    objectClasses = {"top", "groupOfNames"}
)
public class GroupOfNamesEntry {
    @Id
    private Name dn;

    @Attribute(name = "cn")
    private String cn;

    // member holds the DN of each member.
    @Attribute(name = "member")
    private Set<Name> members;

    @Attribute(name = "description")
    private String description;

    public Name getDn() { return dn; }
    public void setDn(Name dn) { this.dn = dn; }
    public String getCn() { return cn; }
    public void setCn(String cn) { this.cn = cn; }
    public Set<Name> getMembers() { return members; }
    public void setMembers(Set<Name> members) {
        this.members = members;
    }
    public String getDescription() { return description; }
    public void setDescription(String description) {
        this.description = description;
    }
}
~~~

Here **Set<Name>** fits when `member` always contains plain DNs. If the server holds special data or alternative DN representations, verify converters and schema before using it.

### 5.2. Repository for groupOfNames

~~~java
package org.example.directory.ldap.openldap;

import java.util.List;
import org.springframework.data.ldap.repository.LdapRepository;

public interface GroupOfNamesRepository
        extends LdapRepository<GroupOfNamesEntry> {

    List<GroupOfNamesEntry> findByCn(String cn);
}
~~~

This repository is strictly for entries mapped as `groupOfNames`. Never use it to read `posixGroup` or AD groups expecting the `members` field to magically map onto another attribute.

### 5.3. Entity for posixGroup

~~~java
package org.example.directory.ldap.posix;

import java.util.Set;
import javax.naming.Name;

import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=groups",
    objectClasses = {"top", "posixGroup"}
)
public class PosixGroupEntry {
    @Id
    private Name dn;

    @Attribute(name = "cn")
    private String cn;

    @Attribute(name = "gidNumber")
    private String gidNumber;

    // memberUid is a username, not a DN.
    @Attribute(name = "memberUid")
    private Set<String> memberUids;

    public Name getDn() { return dn; }
    public void setDn(Name dn) { this.dn = dn; }
    public String getCn() { return cn; }
    public void setCn(String cn) { this.cn = cn; }
    public String getGidNumber() { return gidNumber; }
    public void setGidNumber(String gidNumber) {
        this.gidNumber = gidNumber;
    }
    public Set<String> getMemberUids() { return memberUids; }
    public void setMemberUids(Set<String> memberUids) {
        this.memberUids = memberUids;
    }
}
~~~

Notice the difference: **memberUids** is `Set<String>`. Switching it to `Set<Name>` would no longer match the data type stored by `posixGroup`.

### 5.4. Entity for groupOfUniqueNames

`uniqueMember` uses the `NameAndOptionalUID` syntax. If the application guarantees the directory uses only plain DNs, you can map to `Name`. If you need to preserve optional UIDs, use `String` or a dedicated converter so extra data is not dropped:

~~~java
@Entry(
    base = "ou=groups",
    objectClasses = {"top", "groupOfUniqueNames"}
)
public class GroupOfUniqueNamesEntry {
    @Id
    private Name dn;

    @Attribute(name = "cn")
    private String cn;

    // String preserves both the DN and the optional UID part if present.
    @Attribute(name = "uniqueMember")
    private Set<String> uniqueMembers;
}
~~~

This abbreviated example illustrates only attribute mapping; production classes need constructors, getters, and setters as required by ODM and the application.

### 5.5. Active Directory Requires Its Own Mapping

An AD mapping may require fields like `cn`, `sAMAccountName`, `groupType`, `member`, and AD-specific identifiers. Skeleton example:

~~~java
@Entry(
    base = "OU=Groups",
    objectClasses = {"top", "group"}
)
public class ActiveDirectoryGroupEntry {
    @Id
    private Name dn;

    @Attribute(name = "cn")
    private String cn;

    @Attribute(name = "sAMAccountName")
    private String samAccountName;

    @Attribute(name = "groupType")
    private String groupType;

    @Attribute(name = "member")
    private Set<Name> members;
}
~~~

This is a starter mapping, not a complete AD schema. Verify actual objectClasses, required attributes, binary identifiers, write permissions, and `groupType` semantics on the target domain. Never include `memberOf` in write paths; it is a directory-maintained backlink.

### 5.6. Why Separate Entities?

| Entity | Java member field | LDAP attribute | Meaning |
| --- | --- | --- | --- |
| GroupOfNamesEntry | `Set<Name>` | `member` | Member DNs |
| GroupOfUniqueNamesEntry | `Set<String>` or custom type | `uniqueMember` | `NameAndOptionalUID` |
| PosixGroupEntry | `Set<String>` | `memberUid` | Usernames |
| ActiveDirectoryGroupEntry | `Set<Name>` | `member` | DNs with AD semantics |

Classes may share `cn` and `members` fields, yet their member collections have different types and semantics. Separating classes makes those differences visible to the compiler, mapper, and reviewers right in code.

## 6. Searching Groups with the Right objectClass and Base

With a repository, finders rely on entity properties:

~~~java
List<GroupOfNamesEntry> groups =
        groupOfNamesRepository.findByCn("developers");
~~~

With `LdapTemplate`, specify base, scope, and `objectClass` explicitly:

~~~java
import static org.springframework.ldap.query.LdapQueryBuilder.query;
import org.springframework.ldap.query.SearchScope;

List<GroupOfNamesEntry> groups = ldapTemplate.find(
        query()
            .searchScope(SearchScope.ONELEVEL)
            .where("objectClass").is("groupOfNames")
            .and("cn").is("developers"),
        GroupOfNamesEntry.class);
~~~

This example uses the base declared in `@Entry` on `GroupOfNamesEntry`; the query adds only scope and filter. When searching POSIX groups, filter with `objectClass=posixGroup`. Never use a generic filter on `cn` alone because identical group names can exist across schemas or OUs.

### 6.1. Do Not Use objectClass as a Display Name

`objectClass` names define structure and schema. A group's display name typically comes from `cn` or an application-defined attribute. Never infer a group's schema type from group name strings like `developers`, `admins`, or `operators`.

### 6.2. Handling Duplicate Matches

`cn` is not necessarily unique across an entire directory. If a search returns multiple groups with the same `cn`:

- Narrow the base by OU or naming context.
- Use a controlled business identifier.
- Distinguish group type/schema.
- Return an ambiguity error instead of picking the first element.

Never treat a client-supplied DN as pre-validated or authorized. Resolve groups strictly within the scope permitted by the application service.

## 7. Adding and Removing Members with LdapTemplate

When updating a single member, modifying the exact attribute directly is usually clearer than loading the whole group, mutating a collection, and saving the entity.

### 7.1. Adding a Member to groupOfNames

~~~java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public void addMemberToGroupOfNames(
        LdapTemplate ldapTemplate) {
    Name groupDn = LdapNameBuilder
            .newInstance("ou=groups")
            .add("cn", "developers")
            .build();

    Name userDn = LdapNameBuilder
            .newInstance("ou=people")
            .add("uid", "an")
            .build();

    ModificationItem[] changes = {
        new ModificationItem(
            DirContext.ADD_ATTRIBUTE,
            new BasicAttribute("member", userDn.toString()))
    };

    ldapTemplate.modifyAttributes(groupDn, changes);
}
~~~

The added value is the user's DN. Before invoking modify, the application service must confirm the user exists, the group lies in an authorized scope, and the caller is permitted to manage membership.

### 7.2. Removing a Member from groupOfNames

~~~java
ModificationItem[] changes = {
    new ModificationItem(
        DirContext.REMOVE_ATTRIBUTE,
        new BasicAttribute("member", userDn.toString()))
};

ldapTemplate.modifyAttributes(groupDn, changes);
~~~

If this is the last member, the server may reject it because `groupOfNames` requires `member` per schema. Never delete the `member` attribute altogether expecting the group to remain valid. Policies may retain a controlled technical member, delete the group, or switch to a schema allowing empty groups if supported by the directory.

### 7.3. Adding a Member to posixGroup

In POSIX, the value is a username:

~~~java
ModificationItem[] changes = {
    new ModificationItem(
        DirContext.ADD_ATTRIBUTE,
        new BasicAttribute("memberUid", "an"))
};

ldapTemplate.modifyAttributes(posixGroupDn, changes);
~~~

Never put a user DN into `memberUid`. If a username changes, update groups holding the old username through a controlled workflow.

### 7.4. Adding a Member to groupOfUniqueNames

The operation targets the `uniqueMember` attribute:

~~~java
ModificationItem[] changes = {
    new ModificationItem(
        DirContext.ADD_ATTRIBUTE,
        new BasicAttribute("uniqueMember", userDn.toString()))
};

ldapTemplate.modifyAttributes(groupDn, changes);
~~~

The example above uses plain DNs only. If the directory uses `NameAndOptionalUID`, preserve and handle the optional UID component per syntax rather than forcing it into `Name` or stripping the suffix.

### 7.5. Adding a Member to an Active Directory Group

AD also uses the `member` attribute holding DNs, yet enforces its own rules around group scope, security vs. distribution groups, linked attributes, and write permissions. Test add/remove member operations against a test domain. Never write `memberOf` directly; the server maintains that backlink.

### 7.6. ADD, REMOVE, and REPLACE Are Not Equivalent

| LDAP modification | Meaning | Risk to avoid |
| --- | --- | --- |
| `ADD_ATTRIBUTE` | Adds an attribute or value | Duplicate value may be rejected by the server |
| `REMOVE_ATTRIBUTE` | Removes an attribute or a value | May violate MUST if removing the last value |
| `REPLACE_ATTRIBUTE` | Replaces the entire value set | Can accidentally erase other members |

To add or remove a single member, use ADD/REMOVE with the exact value. Avoid REPLACE-ing the entire member list when a request only changes one person; concurrent requests can overwrite each other if the application reads, mutates, and writes the entire collection.

## 8. Direct Membership, Nested Membership, and Effective Membership

A group entry typically expresses **direct membership**: members listed directly in the attribute. Yet authorization workflows often ask a broader question: does the user belong to this group, including via child groups?

Example:

~~~text
developers
├── uid=an
├── uid=binh
└── group: backend
    ├── uid=chi
    └── uid=dung
~~~

- An and Binh are direct members of `developers`.
- Chi and Dung are direct members of `backend`.
- If `backend` is listed as a member of `developers`, Chi and Dung can be nested/effective members of `developers` per policy.

Basic LDAP schemas do not make every application compute membership recursively. The application must know whether the server supports transitive queries or whether it must traverse the graph itself.

### 8.1. Direct Membership

Direct membership consists of values present directly in `member`/`uniqueMember`/`memberUid`. This is the most portable level because it reflects data stored directly on the entry.

### 8.2. Nested Membership

Nested membership arises when a group can be a member of another group. Being able to store a group's DN in `member` does not mean every server automatically expands nested groups during reads or authorization.

If traversing the graph yourself:

- Use a visited set to prevent cycles like `A → B → A`.
- Cap traversal depth and entry count.
- Handle deleted groups or stale DNs.
- Apply consistent rules to distinguish users from groups.
- Define cache TTLs and invalidation mechanisms when memberships change.

### 8.3. Effective Membership in Active Directory

AD provides the in-chain matching rule with OID **1.2.840.113556.1.4.1941** to query chained DN relationships. This is a Microsoft-specific extension, not a portable filter across all LDAP servers.

Example filter shape:

~~~text
(member:1.2.840.113556.1.4.1941:=CN=An Tran,OU=People,DC=corp,DC=example)
~~~

When building filters from dynamic DNs, escape values per LDAP filter syntax. Never concatenate client-supplied DNs directly into raw filters.

Example with Spring LDAP:

~~~java
import javax.naming.directory.SearchControls;
import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.support.LdapEncoder;

String encodedDn = LdapEncoder.filterEncode(userDn.toString());
String filter =
        "(member:1.2.840.113556.1.4.1941:=" + encodedDn + ")";

List<String> groups = ldapTemplate.search(
        "OU=Groups",
        filter,
        SearchControls.SUBTREE_SCOPE,
        new String[] {"cn"},
        (AttributesMapper<String>) attrs ->
                (String) attrs.get("cn").get());
~~~

Use this query only on Active Directory instances supporting the matching rule. On other servers, use a dedicated adapter/query strategy or traverse nested groups explicitly.

### 8.4. Primary Group in Active Directory

AD stores the primary group via **primaryGroupID** on the user. It references the group's RID within the same domain. This relationship does not necessarily appear as a regular value in the group's `member` or the user's `memberOf`.

Therefore, if business requirements demand accurate effective membership on AD, compute the primary group per AD rules as well. Never read only `memberOf` and conclude the group list is complete.

## 9. memberOf Is Not a Portable Attribute

The name `memberOf` appears across several directories, yet its semantics differ:

- In Active Directory, `memberOf` is a backlink maintained by the `member` linked attribute. Applications do not write it directly.
- In OpenLDAP, `memberOf` generally requires a dedicated overlay/configuration to maintain reverse membership; you cannot assume every server enables it.
- In POSIX groups, `memberUid` does not automatically create a standard `memberOf` attribute on users.
- In `groupOfUniqueNames`, reverse membership requires server- or application-specific mechanisms.

When reading `memberOf`, ask:

1. Does the attribute exist in the schema or is it provided by the server?
2. Is it stored, dynamically computed, or maintained by an overlay/plugin?
3. Does it reflect direct membership only, or also nested membership?
4. Does it include the primary group?
5. Do ACLs allow the bind identity to read it?

Never use `memberOf` as the primary write target when the server manages it as a backlink. Update the schema's authoritative forward attribute, then re-read the backlink if verification is needed.

## 10. Designing a Schema-Independent Domain Model

The domain model should express the business concepts the application needs while preserving direct vs. effective membership semantics. Example:

~~~java
package org.example.directory.domain;

import java.util.Set;

public record DirectoryGroup(
        String groupId,
        String displayName,
        GroupMembershipKind membershipKind,
        Set<String> directMemberIds) {
}

public enum GroupMembershipKind {
    DIRECT_ONLY,
    NESTED_SUPPORTED,
    VENDOR_RESOLVED_EFFECTIVE
}
~~~

Application services should not know whether members are stored in `memberUid` or `uniqueMember`. Define contracts in terms of business identities:

~~~java
package org.example.directory.application;

import java.util.Set;

public interface GroupMembershipDirectory {
    Set<String> findDirectMemberIds(String groupId);

    void addDirectMember(String groupId, String userId);

    void removeDirectMember(String groupId, String userId);
}
~~~

Each adapter translates `userId` into the server's representation:

| Adapter | Resolves userId to | Written attribute |
| --- | --- | --- |
| GroupOfNames adapter | User DN | `member` |
| GroupOfUniqueNames adapter | DN/`NameAndOptionalUID` | `uniqueMember` |
| POSIX adapter | Username | `memberUid` |
| Active Directory adapter | User DN and AD policy | `member`; `memberOf` maintained by server |

If effective membership is needed, define a separate contract or return results carrying explicit membership-kind metadata. Never silently return nested/transitive results from a method named `findDirectMemberIds`.

### 10.1. POSIX Adapter Example

~~~java
package org.example.directory.ldap.posix;

import java.util.Set;
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

import org.example.directory.application.GroupMembershipDirectory;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.stereotype.Component;

@Component
public class PosixGroupMembershipAdapter
        implements GroupMembershipDirectory {

    private final LdapTemplate ldapTemplate;
    private final PosixGroupRepository repository;
    private final PosixUserLookup userLookup;
    private final PosixGroupDnResolver groupDnResolver;

    public PosixGroupMembershipAdapter(
            LdapTemplate ldapTemplate,
            PosixGroupRepository repository,
            PosixUserLookup userLookup,
            PosixGroupDnResolver groupDnResolver) {
        this.ldapTemplate = ldapTemplate;
        this.repository = repository;
        this.userLookup = userLookup;
        this.groupDnResolver = groupDnResolver;
    }

    @Override
    public Set<String> findDirectMemberIds(String groupId) {
        PosixGroupEntry group = requireGroup(groupId);
        return userLookup.toApplicationIds(group.getMemberUids());
    }

    @Override
    public void addDirectMember(String groupId, String userId) {
        PosixGroupEntry group = requireGroup(groupId);
        String uid = userLookup.requireUid(userId);

        ldapTemplate.modifyAttributes(
                group.getDn(),
                new ModificationItem[] {
                    new ModificationItem(
                        DirContext.ADD_ATTRIBUTE,
                        new BasicAttribute("memberUid", uid))
                });
    }

    @Override
    public void removeDirectMember(String groupId, String userId) {
        PosixGroupEntry group = requireGroup(groupId);
        String uid = userLookup.requireUid(userId);

        ldapTemplate.modifyAttributes(
                group.getDn(),
                new ModificationItem[] {
                    new ModificationItem(
                        DirContext.REMOVE_ATTRIBUTE,
                        new BasicAttribute("memberUid", uid))
                });
    }

    private PosixGroupEntry requireGroup(String groupId) {
        Name authorizedDn = groupDnResolver.resolveAuthorized(groupId);
        return repository.findById(authorizedDn)
                .orElseThrow(GroupNotFoundException::new);
    }
}
~~~

This is a skeleton illustrating the adapter boundary; **PosixGroupRepository**, **PosixUserLookup**, **PosixGroupDnResolver**, and exceptions are application components to implement. The resolver returns a DN only after validating `groupId` and caller permissions; the adapter never parses arbitrary DNs sent by clients.

`PosixUserLookup` is also responsible for converting `memberUid` to application user IDs on reads, and converting application user IDs to `uid` on writes. If usernames are already the application's user IDs, that conversion may be simpler; still keep the responsibility inside the adapter.

### 10.2. Define Clear Membership Contracts

Avoid an ambiguous method like `isMember(group, user)` without deciding whether it includes nested/primary membership. Separate them clearly:

- `isDirectMember`: does the group entry list the user directly?
- `isEffectiveMember`: does the user hold membership via direct, nested, or primary group?
- `listDirectMembers`: returns the directly stored representation.
- `listEffectiveMembers`: returns expanded results per server/adapter policy.

Method names must state exact semantics so authorization code never accidentally skips nested groups or grants broader access than intended.

## 11. Differences That Adapters Must Preserve

| Aspect | groupOfNames | groupOfUniqueNames | posixGroup | Active Directory |
| --- | --- | --- | --- | --- |
| Member attribute | `member` | `uniqueMember` | `memberUid` | `member` |
| Value type | DN | `NameAndOptionalUID` | Username | DN |
| Empty group | No, per MUST `member` | No, per MUST `uniqueMember` | Possible if schema allows | Usually possible |
| Reverse membership | Not by default | Not by default | Not by default | `memberOf` backlink |
| Primary group | No equivalent standard concept | No equivalent standard concept | `gidNumber`/Unix account semantics | `primaryGroupID` |
| Nested membership | App/server dependent | App/server dependent | Not defined as group DN nesting in RFC 2307 | Yes, per AD rules |
| Transitive query | Not portable | Not portable | Not portable | Has dedicated matching rule |

Do not collapse all differences into a single boolean or `Set<String>` while discarding metadata. If the application needs to distinguish membership sources, store the membership kind and directory provider in the result.

## 12. Security When Managing Group Membership

Groups are commonly used to grant access permissions. A membership write bug can over-privilege users or lock out many people. Thus, group management needs application-layer authorization and least-privilege directory ACLs.

### 12.1. Never Trust Client-Supplied DNs or Group Names

Clients should submit only business identifiers published by the API. Services must:

1. Resolve the group identifier within a permitted naming context.
2. Resolve the user identifier to a DN or `uid` via the adapter.
3. Verify the caller is authorized to manage that specific group.
4. Confirm both user and group exist and have the expected entry types.
5. Modify only the membership attribute authorized by the use case.

Never accept a raw DN from a client and pass it straight into `modifyAttributes`. A DN is an identifier in the directory, not proof that the caller is authorized to modify that entry.

### 12.2. Filter Escaping and DN Escaping Are Different Concerns

When searching groups by user-supplied values, use `LdapQueryBuilder`:

~~~java
ldapTemplate.search(
        query()
            .base("ou=groups")
            .where("cn").is(validatedGroupName),
        mapper);
~~~

The query builder encodes filter values. When building DNs, use `LdapNameBuilder`/`Rdn`. When you must build a raw LDAP filter for a server extension, encode assertion values using your Spring LDAP version's filter encoder API. **Never substitute DN escaping for filter escaping**, as the two syntaxes follow separate rules.

### 12.3. Least Privilege and ACLs

Separate read and write permissions wherever the use case permits:

- Read-only group services need no permission to modify membership.
- Services managing specific OUs should only edit member attributes within those OUs.
- Do not grant permissions to alter `objectClass`, `groupType`, `gidNumber`, or schemas if the use case only adds users to groups.
- Do not grant write permission on server-managed `memberOf`/backlinks.
- Use separate service identities for provisioning and authentication if their permissions differ.

Test ACLs using the exact bind identity the application runs with. A query succeeding under an administrator account does not prove the production service account has the same rights.

### 12.4. Idempotency and Concurrent Updates

ADDing an already-present value can return duplicate/`attributeOrValueExists`. REMOVing a missing value can also return an error. Application services must decide:

- Adding an already-present member: return success as a no-op or report conflict?
- Removing an absent member: return success as a no-op or report not found?
- Concurrent requests: retry or map result codes appropriately?
- A group updated by multiple services: who is the membership owner?

You can read state beforehand to avoid redundant operations, yet read-then-write still has race conditions. Handle Modify result codes explicitly and define clear idempotency semantics.

A single LDAP `ModifyRequest` on one entry is processed atomically by the server per the protocol. However, a sequence of changes across users, groups, databases, and audits in multiple systems does not automatically form a distributed transaction. Use workflows, retries, journals, or reconciliation.

### 12.5. Do Not Log Sensitive Data

Never log passwords, tokens, raw DNs, raw filters, full member lists, or unnecessary attribute values. You may log metadata:

~~~text
operation=group-member-add
directory=people-primary
groupType=GROUP_OF_NAMES
memberRepresentation=DN
outcome=SUCCESS
correlationId=<opaque-id>
~~~

If audits must identify actors and targets, use controlled opaque references with restricted access and retention. Never turn ordinary application logs into copies of group membership lists.

## 13. Performance and Membership Scale

### 13.1. Choosing Base, Scope, and Projection

When searching groups, keep the base narrow and scope appropriate:

- `ONELEVEL` if groups sit directly inside a known OU.
- `SUBTREE` if nested OU structures are part of the use case.
- Project only `cn`, `member`, or actually needed attributes.
- Enforce count and time limits on request-triggered searches.

Never search an entire naming context just to locate a group whose identifier is already known.

### 13.2. Avoiding N+1 When Resolving Member DNs

A group can have thousands of member DNs. Looking up users one by one creates thousands of LDAP round-trips. Instead:

- Return member references when the API does not need full profiles.
- Batch-resolve using safely constructed filters.
- Cap response sizes and use paging/controls where appropriate.
- Cache profile/member metadata with TTLs and invalidate when the directory changes.
- Handle deleted entries, stale DNs, and referrals.

In Active Directory, the `member` attribute of large groups may be returned via ranged retrieval (for example, `member;range=0-1499`). Never assume a single `Attributes` read contains the full member list; test server limits and implement range iteration when a use case needs all members.

For `posixGroup`, `memberUid` holds usernames, so batch resolution must filter by `uid`. For `groupOfNames`/AD, members are DNs, so batch resolution uses DNs or an appropriate search strategy.

### 13.3. Never Compute Effective Membership by Loading the Whole Directory

Nested groups can form large graphs or cycles. Use server-supported matching rules if their semantics are verified; if traversing yourself, bound depth, visited sets, entry counts, and timeouts. Never retain effective membership results indefinitely when access controls require prompt updates.

### 13.4. Membership Caches Must Have Explicit Policies

Membership changes affect access permissions. When caching:

- Set short TTLs aligned with security requirements.
- Invalidate upon successful add/remove operations.
- Handle changes performed outside the application.
- Never cache errors or empty results as "no membership" if ACL or timeout errors have not been ruled out.
- Clearly distinguish whether the cache holds direct or effective membership.

## 14. Server-Specific Compatibility Testing

An integration test passing against one schema does not prove compatibility with another schema. Build a **contract test suite** per adapter and run it against the matching server/profile.

### 14.1. groupOfNames Test Fixture

~~~ldif
dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: developers
member: uid=an,ou=people,dc=example,dc=org
~~~

Tests must verify:

- ODM reads `cn` and all member DNs.
- Add member appends the exact DN to `member`.
- Remove member deletes only the targeted DN.
- Does not delete the last member if the schema requires at least one value.
- Duplicate adds follow the idempotency policy.

### 14.2. posixGroup Test Fixture

~~~ldif
dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: posixGroup
cn: developers
gidNumber: 2201
memberUid: an
~~~

Tests must verify:

- Mapping uses `Set<String>` for `memberUid`.
- Add/remove writes usernames, never DNs.
- Groups can be empty if the server schema allows.
- Renaming a username triggers the corresponding membership update workflow.

### 14.3. Active Directory Test Fixture

Use a test domain or AD-compatible environment to verify:

- Group `objectClass` and returned attributes.
- Add/remove updates `member`.
- `memberOf` is maintained by the server, never written directly.
- `groupType`/security scope match policy.
- `primaryGroupID` is evaluated separately.
- Nested membership queries use the right matching rule and return expected results.

Never use an OpenLDAP test container to conclude AD matching rules, primary groups, or `groupType` work properly.

### 14.4. Integration Test Example for the groupOfNames Adapter

~~~java
package org.example.directory.ldap.openldap;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

@SpringBootTest
class GroupOfNamesIntegrationTest {
    @Autowired
    private LdapTemplate ldapTemplate;

    @Autowired
    private GroupOfNamesRepository repository;

    @Test
    void mapsMemberAsDnAndAddsOneMember() {
        Name groupDn = LdapNameBuilder
                .newInstance("ou=groups")
                .add("cn", "developers")
                .build();
        Name userDn = LdapNameBuilder
                .newInstance("ou=people")
                .add("uid", "binh")
                .build();

        GroupOfNamesEntry before = repository.findById(groupDn)
                .orElseThrow();
        assertTrue(before.getMembers().stream()
                .anyMatch(member -> member.toString().contains("uid=an")));

        ldapTemplate.modifyAttributes(
                groupDn,
                new ModificationItem[] {
                    new ModificationItem(
                        DirContext.ADD_ATTRIBUTE,
                        new BasicAttribute("member", userDn.toString()))
                });

        GroupOfNamesEntry after = repository.findById(groupDn)
                .orElseThrow();
        assertEquals(2, after.getMembers().size());
    }
}
~~~

The fixture must seed user Binh before the test; the test must clean up or reset the directory afterward. This is a skeleton example, not a standalone runnable test without test LDAP configuration.

### 14.5. Contract Test Matrix

| Case | groupOfNames | groupOfUniqueNames | posixGroup | AD group |
| --- | --- | --- | --- | --- |
| Read direct members | `member` DN | `uniqueMember` | `memberUid` | `member` |
| Add member | DN | `NameAndOptionalUID`/DN | username | DN |
| Remove member | DN | `NameAndOptionalUID`/DN | username | DN |
| Empty group | Schema MUST `member` | Schema MUST `uniqueMember` | Per schema | Per AD policy |
| Reverse membership | Not by default | Not by default | Not by default | `memberOf` backlink |
| Nested membership | App/server policy | App/server policy | Not by default | Matching rule/AD semantics |
| Primary group | No | No | POSIX gid semantics | `primaryGroupID` |
| Duplicate add | Result code/idempotency | Result code/idempotency | Result code/idempotency | Result code/idempotency |
| ACL denied | Verify result | Verify result | Verify result | Verify result |
| Rename user | Verify DN references | Verify `uniqueMember` references | Verify username membership | Verify linked attributes/AD |

## 15. Common Errors and Resolutions

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Search misses POSIX members | Searching `member` instead of `memberUid` | Use the `posixGroup` adapter and filter the right attribute |
| Server rejects creating empty group | `groupOfNames`/`groupOfUniqueNames` requires `member`/`uniqueMember` | Choose a schema allowing empty groups or adjust policy |
| Add member reports duplicate | Value already exists | Handle result code per idempotency contract |
| Removing last member fails | Violates MUST attribute | Do not delete the last value or delete the group per policy |
| User DN stored in `memberUid` | Confused member representation | Resolve DN to `uid` before writing |
| Username stored in `member` | Confused member representation | Resolve user to DN |
| `memberOf` has no values | Server lacks/unconfigured reverse membership or hidden by ACL | Check server/overlay/schema and ACLs |
| Writing `memberOf` fails | Server-managed backlink | Modify the authoritative `member` attribute or server config |
| AD misses group memberships | Reading only `memberOf`, ignoring primary group | Compute `primaryGroupID` per AD semantics |
| User in nested group is not found | Checking only direct membership | Traverse or use server-supported transitive queries |
| Nested membership loops forever | Group graph contains a cycle | Use a visited set and depth limits |
| Renaming user leaves stale membership | DN or `uid` stored as a reference | Design sync and reconciliation workflows |
| Wrong ODM mapping | Entity uses `objectClass`/attributes from another schema | Separate entities and repositories per server profile |
| Test passes on one LDAP but fails in production | Different schema/ACL/vendor behavior | Run contract tests against the matching server type |

## 16. Checklist Before Supporting a New LDAP Server

- [ ] Identify vendor, version, and naming contexts.
- [ ] Read Root DSE and schema definitions.
- [ ] Identify group `objectClass` and MUST/MAY attributes.
- [ ] Identify membership attribute and value syntax.
- [ ] Check whether empty groups are valid.
- [ ] Check whether `memberOf`/reverse membership exists and what maintains it.
- [ ] Determine nested group and primary group semantics.
- [ ] Determine how DN/username renames affect membership.
- [ ] Verify ACLs for the service bind identity.
- [ ] Create dedicated entities/adapters and never mix repositories.
- [ ] Write contract tests for read/add/remove/duplicate/empty/ACL cases.
- [ ] Test against the exact server/version used in production.

## 17. Practice Exercises

1. Compare LDIF entries of `groupOfNames` and `posixGroup`. Explain why a `member` DN cannot directly substitute for `memberUid`.
2. Inspect the `groupOfUniqueNames` schema and explain how `NameAndOptionalUID` differs from a plain DN.
3. Create `GroupOfNamesEntry` and `PosixGroupEntry`. Why use `Set<Name>` for `member` and `Set<String>` for `memberUid`?
4. Write two `addMember` adapters: one writing `member` as a DN, and one writing `memberUid` as a username.
5. Try deleting the last member of a `groupOfNames` entry on a test server. Explain the schema result.
6. Distinguish direct membership from effective membership using a nested group example.
7. Why might `memberOf` be absent on OpenLDAP while typically present on AD?
8. Write a policy computing AD primary groups and explain why reading `memberOf` alone is insufficient.
9. Design an API clearly separating `findDirectMemberIds` and `findEffectiveMemberIds`.
10. Write contract tests running the same interface against OpenLDAP and an AD test environment; identify which parts need separate implementations.
11. Design a workflow for when a user is renamed while memberships store DNs or usernames.
12. Propose an idempotent add/remove strategy when two requests arrive concurrently.

## 18. Summary

LDAP groups have no universal schema. **groupOfNames** stores DNs in `member` and requires `member`; **groupOfUniqueNames** uses `uniqueMember` with `NameAndOptionalUID` syntax; **posixGroup** stores usernames in `memberUid` and carries `gidNumber`; **Active Directory groups** use `member`/`memberOf` along with `groupType`, `primaryGroupID`, and AD-specific semantics.

Before writing mappings, inspect the schema and verify ACLs, MUST/MAY attributes, syntaxes, direct/nested membership, empty groups, and reverse membership. In Spring Data LDAP, create separate entities/repositories per schema, and use `LdapTemplate` when updating a single member value. Keep business contracts in the domain layer and translate representations inside adapters. That way, switching LDAP servers becomes a matter of swapping adapters and running contract tests rather than rewriting all business logic.

### References

- [Spring LDAP Reference](https://docs.spring.io/spring-ldap/reference/) — ODM, LdapTemplate, query builders, and LDAP operations.
- [Spring LDAP — Object-Directory Mapping](https://docs.spring.io/spring-ldap/reference/odm.html) — `objectClass` matching, `@Entry`, `@Attribute`, `@DnAttribute`, and `Name` collection mapping.
- [Spring LDAP — LdapEncoder API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/support/LdapEncoder.html) — `filterEncode` and `nameEncode`.
- [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/) — `LdapRepository` and entity mapping.
- [RFC 4519 — LDAP Schema for User Applications](https://www.rfc-editor.org/rfc/rfc4519) — `groupOfNames`, `groupOfUniqueNames`, and common schemas.
- [RFC 2307 — An Approach for Using LDAP as a Network Information Service](https://www.rfc-editor.org/rfc/rfc2307) — `posixGroup`, `memberUid`, and POSIX account information.
- [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511) — Search, Modify, and result codes.
- [Microsoft Learn — Group Objects](https://learn.microsoft.com/en-us/windows/win32/ad/group-objects) — Active Directory group objects and membership.
- [Microsoft Learn — LDAP_MATCHING_RULE_IN_CHAIN](https://learn.microsoft.com/en-us/windows/win32/adsi/search-filter-syntax) — extended matching rule for chained linked attributes.
