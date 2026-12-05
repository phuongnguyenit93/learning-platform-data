# Changing @DnAttribute Fields and ODM Update Behavior

An LDAP entry is identified by a **Distinguished Name (DN)**, not by a numeric key like a record in a relational database. When a Java entity uses `@DnAttribute` to incorporate a field into the DN, changing that field can **change the entry's position or name in the LDAP tree**, rather than merely editing an ordinary attribute.

A notable detail in **Spring LDAP Object-Directory Mapping (ODM)** is that `LdapTemplate.update(Object)` has two distinct execution branches:

- If the entity's DN **does not change**, ODM reads the current state, computes attribute differences, and calls `modifyAttributes`.
- If the DN **recomputed differs from the old `@Id`**, the API documentation describes **`unbind` of the old entry followed by `bind` of the new entry**, rather than an atomic LDAP Modify DN operation.

This directly impacts the safety of username change features, OU moves, and editing data referenced by groups.

This lesson belongs to the **Rename and Move** chapter of the `SPRING_DATA_LDAP` module. You will examine the interaction among `@Entry(base)`, `@DnAttribute`, `@Id`, Spring Data LDAP repositories, `LdapTemplate`, and the LDAP server; compare ODM updates with explicit `rename` operations; and test data, schema, ACLs, and consistency of referencing DNs.

## 1. Objectives

After this lesson, you will be able to:

1. Distinguish **attribute modification** from **DN/RDN change** in LDAP.
2. Explain the roles of `@Entry(base)`, `@Id`, `@DnAttribute(index=...)`, `@Attribute`, and `@Transient` when ODM maps an entry.
3. Predict when `LdapTemplate.update(entity)` uses `modifyAttributes` versus when it takes the **unbind/bind** branch.
4. Understand why changing `@DnAttribute` can cause data or reference loss if applied without proper controls.
5. Use `LdapTemplate.rename(oldDn, newDn)` when you want to explicitly issue an LDAP Modify DN.
6. Design a username-change / OU-move use case with validation, authorization, target-name checks, group checks, and auditing.
7. Write integration tests proving the actual DN in LDAP changed properly, rather than checking only Java fields.
8. Distinguish ODM capabilities from the directory server's own capabilities and limitations.

## 2. Context: An Employee and a Group

Suppose a directory has the tree:

~~~text
dc=example,dc=org
├── ou=people
│   ├── uid=lan
│   └── uid=minh
├── ou=staff
└── ou=groups
    └── cn=engineering
~~~

Lan's initial entry:

~~~ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Nguyen Thi Lan
sn: Nguyen
mail: lan@example.org
title: Backend Developer
~~~

The group references Lan by full DN:

~~~ldif
dn: cn=engineering,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: engineering
member: uid=lan,ou=people,dc=example,dc=org
member: uid=minh,ou=people,dc=example,dc=org
~~~

The requirements:

- **Update job title** from `Backend Developer` to `Senior Backend Developer`: DN **does not change**.
- **Change username** from `lan` to `lan.nguyen`: RDN changes from `uid=lan` to `uid=lan.nguyen`.
- **Move OU** from `ou=people` to `ou=staff`: parent DN changes.
- In both DN-change scenarios, `member` values in the group may still point to the **old DN** if the server lacks a reference-updating mechanism.

A Java application that only inspects `person.getUid()` will miss this entire set of consequences.

## 3. Distinguishing RDN, DN, Attributes, and Base

| Component | Example | Role |
| --- | --- | --- |
| `spring.ldap.base` | `dc=example,dc=org` | Root for relative operations through `ContextSource`. |
| `@Entry(base)` | `ou=people` | Base for the entity type when ODM **computes DNs**. |
| RDN | `uid=lan` | Direct naming component under the parent entry. |
| Context-relative DN | `uid=lan,ou=people` | Typically the `Name` used by `LdapTemplate` when a base is configured. |
| Full DN | `uid=lan,ou=people,dc=example,dc=org` | Distinguished name across the entire directory. |
| `uid` as an entry attribute | `uid: lan` | LDAP attribute value; may simultaneously serve as the RDN. |
| `@Id Name` | `uid=lan,ou=people` | Mapped entity identity, not an auto-increment key. |

In our example:

~~~text
uid=lan,ou=people,dc=example,dc=org
  │         │           │
  │         │           └── ContextSource base
  │         └────────────── @Entry(base)
  └──────────────────────── RDN from @DnAttribute(uid)
~~~

**The RDN sits on the left side of the DN**, with parents to the right. Changing `uid` on an entry whose RDN is `uid=lan` does not automatically rename the entry on the server if you only send an LDAP Modify for attributes. In LDAP, renaming typically requires **Modify DN** or an ODM mechanism designed to relocate entries.

## 4. Mapping Annotation Roles Correctly

Example Spring Boot connection to a directory with `spring.ldap.base=dc=example,dc=org`:

~~~yaml
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: cn=svc-directory-writer,ou=service,dc=example,dc=org
    password: "${LDAP_BIND_PASSWORD}"
~~~

The LDAP configuration must pair with valid TLS and sufficient ACLs for approved write operations.

### 4.1. Single-RDN User Entity

`DirectoryPerson.java`:

~~~java
package com.example.directory.model;

import javax.naming.Name;

import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.DnAttribute;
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

    @DnAttribute(value = "uid", index = 0)
    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "sn")
    private String surname;

    @Attribute(name = "mail")
    private String email;

    @Attribute(name = "title")
    private String title;

    public Name getDn() { return dn; }
    public void setDn(Name dn) { this.dn = dn; }

    public String getUid() { return uid; }
    public void setUid(String uid) { this.uid = uid; }

    public String getCommonName() { return commonName; }
    public void setCommonName(String commonName) {
        this.commonName = commonName;
    }

    public String getSurname() { return surname; }
    public void setSurname(String surname) {
        this.surname = surname;
    }

    public String getEmail() { return email; }
    public void setEmail(String email) {
        this.email = email;
    }

    public String getTitle() { return title; }
    public void setTitle(String title) {
        this.title = title;
    }
}
~~~

Here:

- `@Entry` declares the entity's `objectClass` set and `base`.
- `@Id` holds the entry's DN. Its field type must derive from `javax.naming.Name`.
- `@DnAttribute` extracts the `uid` component from the DN and participates in **DN computation** when `index` is declared.
- `@Attribute(name="uid")` ensures `uid` is also mapped as a directory attribute, not solely present in the name.
- `cn` and `sn` are mandatory attributes inherited by `inetOrgPerson` from `person`.

**Data type constraint:** a field annotated with `@DnAttribute` must be `String` per Spring LDAP ODM. Do not declare `Name` or `List<String>` on a field directly using this annotation.

### 4.2. Index Must Be Complete to Compute DNs Automatically

When an entity has multiple `@DnAttribute` fields, every field used to **compute the DN** must declare an `index`. Using `@DnAttribute(value="uid")` without an index still extracts the value from the DN on read, but you should not expect ODM to have enough information to compute a DN or move an entry on update.

With a single `uid` RDN directly beneath `@Entry(base="ou=people")`, `index=0` is the simplest case.

### 4.3. @DnAttribute Does Not Automatically Make a Field Transient

Per ODM documentation, a Java field **is still mapped to an LDAP attribute by default** even when annotated with `@DnAttribute`. If a field is only used to compute the path (e.g., an organizational OU) and you **do not want it stored as an entry attribute**, add `@Transient`.

Do not treat `@DnAttribute` as a "read-only" marker: if the application lets callers edit this field and calls `update`, the entry's name can change.

## 5. Reading the Entity and Retaining the Initial DN

Reading an entry via `LdapTemplate`:

~~~java
import javax.naming.Name;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

Name oldDn = LdapNameBuilder.newInstance("ou=people")
        .add("uid", "lan")
        .build();

DirectoryPerson person =
        ldapTemplate.findByDn(oldDn, DirectoryPerson.class);
~~~

Under this configuration, `oldDn` is the **relative** DN `uid=lan,ou=people`. On the ODM-mapped entity:

~~~text
person.getDn()    = uid=lan,ou=people
person.getUid()   = lan
person.getTitle() = Backend Developer
~~~

`@Id` holds the **DN that was read**, serving as the baseline for ODM to detect the old name when recomputing the DN from `@DnAttribute` fields.

Key reminder: when verifying a rename flow, store `oldDn` in a **separate variable** before modifying the entity. After `update` succeeds, ODM may update `@Id` on the passed-in object; inspecting `person.getDn()` only after the call will not tell you the original name.

## 6. Case A: Modifying an Attribute Not Participating in the DN

Example modifying only the job title:

~~~java
DirectoryPerson person =
        ldapTemplate.findByDn(oldDn, DirectoryPerson.class);

person.setTitle("Senior Backend Developer");
ldapTemplate.update(person);
~~~

`uid` and any other `@DnAttribute` fields remain unchanged. The DN computed from the entity is still `uid=lan,ou=people`.

Per the Javadoc of `LdapOperations.update(Object)`, when the computed DN **does not differ** from `@Id`, ODM:

1. Reads the current entry state from LDAP.
2. Compares the mapped Java data against existing attributes.
3. Computes appropriate `ModificationItem` entries.
4. Calls `modifyAttributes(...)` to update attributes.

Expected result:

~~~text
DN before: uid=lan,ou=people,dc=example,dc=org
DN after:  uid=lan,ou=people,dc=example,dc=org

title before: Backend Developer
title after:  Senior Backend Developer
~~~

**This is an attribute modification, not a rename.** The write can still fail due to schema/ACL issues or concurrent modification conflicts. Do not assume unmapped attributes are preserved across every mapping strategy; verify against your actual framework version and directory.

## 7. Case B: Changing @DnAttribute on a Loaded Entity

This is the core focus of the lesson.

~~~java
Name originalDn = LdapNameBuilder
        .newInstance("ou=people")
        .add("uid", "lan")
        .build();

DirectoryPerson person =
        ldapTemplate.findByDn(originalDn, DirectoryPerson.class);

// For EXPERIMENTATION ONLY on a test directory.
person.setUid("lan.nguyen");
ldapTemplate.update(person);
~~~

With `@Entry(base="ou=people")` and `@DnAttribute(index=0)`:

~~~text
@Id before:        uid=lan,ou=people
Recomputed DN:     uid=lan.nguyen,ou=people
Full DN after:     uid=lan.nguyen,ou=people,dc=example,dc=org
~~~

### 7.1. What Exactly Does ODM Do?

Reference documentation states that ODM can **handle moving an entry automatically** when a DN-participating field changes. However, read the Javadoc of `LdapTemplate.update(Object)` carefully:

- If `@Id` **is already set** and **the computed DN differs from `@Id`**, this branch is described as **`unbind(oldDn)` followed by `bind(newEntry)`**.
- If the name **did not change**, attribute comparison and `modifyAttributes(...)` are used.
- If the DN is computed/changed during execution, the `@Id` value on the object may be updated.

**Do not equate "ODM auto-move" with an atomic LDAP ModifyDN/Rename.** Semantically, `unbind + bind` means **delete the old entry, then create a new entry**. Those two requests can have very different consequences from a single LDAP Modify DN.

~~~mermaid
sequenceDiagram
    autonumber
    participant S as Service
    participant O as LdapTemplate.update(entity)
    participant D as LDAP Server
    S->>O: Entity with old @Id, new uid
    O->>O: Compute new DN from @DnAttribute(index)
    alt old DN == new DN
        O->>D: Read current state
        O->>D: Modify attributes
    else old DN != new DN
        O->>D: Unbind / Delete old DN
        D-->>O: Delete success or error
        O->>D: Bind / Add entry at new DN
        D-->>O: Add success or error
    end
    O-->>S: Complete / exception
~~~

The diagram above is the **behavioral model described in the Javadoc**, not a guarantee that every other library or repository invokes the exact same method sequence across all versions. When using a Spring Data LDAP repository, verify precisely which ODM call path `save` delegates to in your version.

### 7.2. Why Is unbind + bind Risky?

| Risk | Potential consequence |
| --- | --- |
| Delete succeeds, re-create fails | Old DN is gone, new DN does not exist either; backup recovery may be needed. |
| Entry has operational attributes | Server-managed attributes, metadata, and unmapped values may not be recreated identically. |
| `groupOfNames.member` references old DN | Groups may retain stale references. |
| Entry has child entries | Deleting a parent entry with children is usually rejected by directories (e.g., `notAllowedOnNonLeaf`). |
| Server requires different ACLs for Delete vs Add | Account may have attribute-edit permissions but lack delete/create permissions. |
| Audit/replication mechanisms | May observe a Delete and Add instead of a Rename, generating distinct events. |
| Concurrent requests | No isolation across the two-step sequence; another request can interleave. |
| Preservation of unmapped ODM attributes | No guarantee all remaining attributes are preserved. |

**Important:** this is not a bug where "`@DnAttribute` is broken." ODM may be behaving exactly as designed while **failing to meet the business requirements for identity and data preservation**.

### 7.3. Error Behavior to Verify

For instance, suppose `uid=lan.nguyen,ou=people` already exists. Calling `update` to change `uid=lan` to that name can produce a target name collision error. **Never assume the old DN remains intact after every failure mode**, since the documented branch performs delete before create.

Accordingly, do not use automatic ODM move as the default approach for important accounts with groups, ACLs, audits, passwords, or server-managed metadata.

## 8. Case C: Proactively Using LDAP Modify DN via rename

If the use case is genuinely to **rename an RDN or move an entry**, `LdapTemplate.rename(oldDn, newDn)` instructs the LDAP server to execute the corresponding **Modify DN / Rename** operation, rather than forcing the application to Delete then Add.

~~~java
import javax.naming.Name;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public final class DirectoryRenamer {

    private final LdapTemplate ldapTemplate;

    public DirectoryRenamer(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void renameUid(String oldUid, String newUid) {
        validateUid(oldUid);
        validateUid(newUid);

        Name oldDn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", oldUid)
                .build();

        Name newDn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", newUid)
                .build();

        if (oldDn.equals(newDn)) {
            return;
        }

        // Execute only after authenticating/authorizing the request.
        ldapTemplate.rename(oldDn, newDn);
    }

    private static void validateUid(String uid) {
        if (uid == null
                || !uid.matches("[a-z][a-z0-9._-]{2,31}")) {
            throw new IllegalArgumentException("Invalid uid");
        }
    }
}
~~~

**Both DNs in this example are relative to `spring.ldap.base=dc=example,dc=org`.** To change a username, the service does not need to accept arbitrary DNs from an HTTP client. It only takes `oldUid` and `newUid` per business conventions and constructs DNs under a fixed branch.

### 8.1. Strengths and Limits of rename

| Criterion | `LdapTemplate.rename` | ODM `update` when recomputed DN differs |
| --- | --- | --- |
| Operation intent | Move/rename an entry via LDAP Modify DN. | ODM relocates the entity to the computed DN. |
| Documented Javadoc behavior | Move entry to new DN. | `unbind(old)` then `bind(new)`. |
| Preservation of entry/server-managed metadata | Generally better suited for true renames, directory-dependent. | Risks metadata being recreated or lost. |
| Target name already exists | Server may return conflict. | Add step after Delete may fail; aftermath must be handled. |
| Group references | Not automatically updated by all servers by default. | Not automatically updated by default. |
| Parent/ACL/naming context | Requires permissions and server support. | Requires Delete/Add permissions and matching schema. |
| Multi-step transactions | Rename itself is one LDAP operation, but subsequent group updates are not automatically atomic. | Separate Delete/Add sequence; atomicity not guaranteed. |

**Not all LDAP servers allow moves across naming contexts or different directories.** Moving from `dc=example,dc=org` to another server's suffix may require a cross-system migration mechanism rather than a single `rename`.

### 8.2. Old RDN and the uid Attribute

In LDAP Modify DN, **keeping or removing the old RDN value** depends on the request's `deleteOldRDN` flag and client/server support. `LdapTemplate.rename` as shown above does not expose a separate `deleteOldRDN` parameter.

Therefore, after Rename you must re-read `uid` and the DN to verify:

- Does the new DN match `uid=lan.nguyen`?
- Does the `uid` attribute contain the new value?
- Is the old value `lan` still present, and does that comply with policy?
- What value does `@DnAttribute` hold on the reloaded entity if the attribute is multi-valued?

Never assume rename always removes old values across all directories. If business rules require a single unique username, clarify the Modify DN mechanism, schema, and target server behavior.

## 9. Synchronizing the Java Entity After rename

When calling `ldapTemplate.rename(oldDn, newDn)` **directly**, any previously held Java object does not automatically know the entry was renamed. The straightforward approach is to **re-read the entity at the new DN**.

~~~java
Name oldDn = LdapNameBuilder.newInstance("ou=people")
        .add("uid", "lan")
        .build();

Name newDn = LdapNameBuilder.newInstance("ou=people")
        .add("uid", "lan.nguyen")
        .build();

ldapTemplate.rename(oldDn, newDn);

DirectoryPerson moved =
        ldapTemplate.findByDn(newDn, DirectoryPerson.class);

// Subsequent DTO/logic uses the freshly loaded entry:
String currentUid = moved.getUid();
Name currentDn = moved.getDn();
~~~

**Do not** keep a stale `DirectoryPerson` in a cache and call `update` after a rename without re-checking `@Id`. A stale entity may still hold the source DN and trigger a `NameNotFound` error or an unintended update path.

Also evaluate which caches, events, and non-LDAP systems store DNs as keys. Renaming an entry does not mutate Java references inside other services.

## 10. Changing Multiple @DnAttribute Fields to Move Between OUs

Suppose the directory has the tree:

~~~text
dc=example,dc=org
└── ou=people
    ├── ou=engineering
    │   └── uid=lan
    └── ou=sales
        └── uid=mai
~~~

If the entity needs to model **two components beneath `ou=people`**, use `index`:

~~~java
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.DnAttribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;
import org.springframework.ldap.odm.annotations.Transient;

@Entry(
    base = "ou=people",
    objectClasses = {
        "top", "person", "organizationalPerson", "inetOrgPerson"
    }
)
public class DepartmentPerson {

    @Id
    private Name dn;

    @DnAttribute(value = "ou", index = 0)
    @Transient
    private String department;

    @DnAttribute(value = "uid", index = 1)
    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String cn;

    @Attribute(name = "sn")
    private String sn;

    // Add constructors/getters/setters in a real project.
}
~~~

Ordering explained:

~~~text
uid=lan,ou=engineering,ou=people,dc=example,dc=org
   |           |               |
   |           |               +-- @Entry(base), then ContextSource.base
   |           +------------------ @DnAttribute(index=0): closest to base
   +------------------------------ @DnAttribute(index=1): farther from base
~~~

If `department` changes from `engineering` to `sales`, the computed DN changes from:

~~~text
uid=lan,ou=engineering,ou=people
~~~

to:

~~~text
uid=lan,ou=sales,ou=people
~~~

**Changing the `department` field in Java does not auto-create a new OU** and does not guarantee the Move succeeds. The target OU must exist; the service account needs permissions on both source and target branches; and the server schema/configuration must permit the move. If `ldapTemplate.update(departmentPerson)` is used, account for the **unbind/bind branch** described in section 7.

In directory management projects, separate the **"update department info"** use case (business attribute) from **"move entry to another OU"** (DN relocation). These two concepts should not be accidentally coupled just by picking `department` as a `@DnAttribute`.

## 11. Choice: Let ODM Compute the DN or Set the DN Explicitly?

### Option A: Let ODM Compute Automatically from @DnAttribute

Suitable when:

- The DN has a stable structure.
- Every component is mapped with `@DnAttribute(index=...)` completely.
- The use case accepts the behavior and risks of ODM `update`.
- Integration tests exist for both unchanged-DN and changed-DN scenarios.

Unsuitable if you strictly require preserving the original entry and cannot tolerate a Delete/Add path on name changes.

### Option B: Assign @Id Name Explicitly

~~~java
Name relativeDn = LdapNameBuilder.newInstance("ou=people")
        .add("uid", "lan")
        .build();

DirectoryPerson person = new DirectoryPerson();
person.setDn(relativeDn);
person.setUid("lan");
// ... set cn, sn ...
~~~

Once `@Id` is assigned, create/update can use that DN. However, **you cannot infer that editing `uid` leaves the DN untouched** if the class still has `@DnAttribute(index=...)` and the `update` path compares the computed DN against `@Id`.

**Do not manually overwrite `@Id` with the new DN before update to "trick" ODM**: doing so loses the original name and may target the wrong entry or fail with not-found. If you truly want to rename, call `rename(old, new)` with both names and reload.

### Option C: Immutable Identifier, Change Display Info Only

If business rules allow, pick a stable identifier as the RDN (a managed, unchanging `uid`) and update only `cn`, `displayName`, `title`, or `mail`. For example, a user changes their full name without changing `uid`.

This is usually the simplest way to avoid breaking DN references in groups and external applications. Still, an immutable identifier must be designed from the start—it does not arise automatically from the LDAP schema.

## 12. Is Repository.save the Same as LdapTemplate.update?

Spring Data LDAP typically uses:

~~~java
import org.springframework.data.ldap.repository.LdapRepository;

public interface DirectoryPersonRepository
        extends LdapRepository<DirectoryPerson> {
}
~~~

and:

~~~java
DirectoryPerson person = repository.findById(oldDn)
        .orElseThrow();

person.setTitle("Senior Backend Developer");
repository.save(person);
~~~

Note the two API layers:

- **Spring LDAP ODM** defines `LdapTemplate.create/update/delete` and DN computation logic.
- **Spring Data LDAP repository** provides `save/findById/delete` using the repository's own strategy to decide whether an entity is new or existing.

Do not infer that `repository.save(entity)` is **always** identical to `ldapTemplate.update(entity)` in every scenario or version. Verify via integration tests and documentation for your exact version, especially when `@Id` is null, when changing `@DnAttribute`, or when the repository uses a custom-configured template.

For Rename/Move use cases with strict policies, an explicit service calling `LdapTemplate.rename` is usually easier to audit than relying on side effects of `save` on an identifier field.

## 13. Risks with Groups, DN References, and ACLs

An LDAP group may contain:

~~~ldif
dn: cn=engineering,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: engineering
member: uid=lan,ou=people,dc=example,dc=org
member: uid=minh,ou=people,dc=example,dc=org
~~~

After Lan's DN changes to `uid=lan.nguyen,ou=people,dc=example,dc=org`, the `member` attribute **may still hold the old DN**.

### 13.1. Does the Directory Fix member Automatically?

Do not assume so. Some LDAP servers have a **referential integrity overlay/plugin** that updates DNs inside referencing attributes when an entry is renamed/deleted. Other servers lack it or do not have it enabled.

Therefore:

1. Check the directory configuration in the actual deployment environment.
2. Perform a Rename on a test fixture.
3. Re-read the group to inspect `member` values.
4. If the server does not auto-update, design a reference-update workflow and post-incident reconciliation.
5. Evaluate groups, ACLs, and external systems storing DNs in their own ways.

**Never write a Modify operation that replaces the entire `member` list just to update one person's DN.** Use targeted modifications or an approved server-side process, and account for race conditions.

### 13.2. Rename Permissions Differ from Attribute Edit Permissions

An LDAP account may be allowed to edit `title`, yet forbidden from:

- Changing the `uid` RDN.
- Moving an entry to a new OU.
- Creating an entry under the target parent.
- Deleting an entry under the source parent.
- Modifying referencing groups.

These ACLs vary by directory and may have subtree-specific rules. Test using **the exact Bind DN the application uses**, not only an admin account. If you get `insufficientAccessRights (50)`, do not blindly escalate privileges just to make tests pass.

## 14. Designing a Separate Username-Change API

Never let clients submit a `DirectoryPerson` containing `dn`, `objectClass`, and sensitive fields to save the entity directly. Renaming an RDN has very different implications from updating a regular profile.

### 14.1. DTO for Rename Requests

`RenameUidRequest.java`:

~~~java
package com.example.directory.api;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Pattern;

public record RenameUidRequest(
        @NotBlank
        @Pattern(regexp = "[a-z][a-z0-9._-]{2,31}")
        String newUid
) {}
~~~

The target account comes from the path or authenticated service context. **Never** accept a new DN, parent OU, or `objectClass` from the client when the business operation is merely changing a username under `ou=people`.

### 14.2. Service Controlling Before and After Rename

~~~java
package com.example.directory.service;

import javax.naming.Name;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Service;

@Service
public class RenameUidService {

    private final LdapTemplate ldapTemplate;

    public RenameUidService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public DirectoryPerson rename(String oldUid, String newUid) {
        validateUid(oldUid);
        validateUid(newUid);

        // Before this step, the security layer must authorize the actor and
        // target. If needed, inspect related groups and policies.
        Name oldDn = dnFor(oldUid);
        Name newDn = dnFor(newUid);

        if (oldDn.equals(newDn)) {
            return ldapTemplate.findByDn(oldDn, DirectoryPerson.class);
        }

        // Explicit DN transition path (LDAP Modify DN):
        ldapTemplate.rename(oldDn, newDn);

        // Do not reuse the stale entity holding the old @Id after Rename.
        // Re-read to confirm the data actually returned by the server.
        return ldapTemplate.findByDn(newDn, DirectoryPerson.class);
    }

    private static Name dnFor(String uid) {
        return LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();
    }

    private static void validateUid(String uid) {
        if (uid == null
                || !uid.matches("[a-z][a-z0-9._-]{2,31}")) {
            throw new IllegalArgumentException("Invalid uid");
        }
    }
}
~~~

**This example does not automatically update groups** and does not include locking/reconciliation. It only illustrates deliberately choosing Modify DN and reloading the entity under its new name. Real applications must add authorization, conflict checks, auditing, reference workflows, and failure handling.

### 14.3. Controller Using DTOs, Not Entities

~~~java
package com.example.directory.web;

import jakarta.validation.Valid;

import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/v1/people")
public class PersonRenameController {

    private final RenameUidService service;

    public PersonRenameController(RenameUidService service) {
        this.service = service;
    }

    @PostMapping("/{oldUid}/rename")
    public void rename(
            @PathVariable String oldUid,
            @Valid @RequestBody RenameUidRequest request) {
        service.rename(oldUid, request.newUid());
    }
}
~~~

A rename endpoint should typically be restricted to administrators or callers with explicit business authorization. Never change a username from client input without checking ownership and permissions.

## 15. Hands-On with a Test LDAP Server

Prepare a test directory containing:

~~~text
dc=example,dc=org
├── ou=people
│   └── uid=lan
├── ou=staff
└── ou=groups
    └── cn=engineering
~~~

Parent entries must exist, and the server must have `inetOrgPerson` and `groupOfNames` schemas. The test account needs permissions for Modify, Delete/Add (if testing ODM update), and Rename in the appropriate branches.

### 15.1. Verify Before the Operation

~~~bash
ldapsearch -LLL -x \
  -H ldaps://ldap.example.org:636 \
  -D "cn=svc-directory-writer,ou=service,dc=example,dc=org" -W \
  -b "uid=lan,ou=people,dc=example,dc=org" -s base \
  "(objectClass=inetOrgPerson)" \
  dn uid cn sn mail title
~~~

Expected to see Lan. `-W` prompts interactively for the password, avoiding putting secrets directly into the command.

### 15.2. Try Editing title (DN Unchanged)

Call the service using `ldapTemplate.update` after changing only `title`; re-read by the **old DN**. Expected:

- DN stays `uid=lan,ou=people,dc=example,dc=org`.
- `title` has changed.
- `uid`, `cn`, and `sn` remain schema-valid.
- No new entry created under a different DN.

### 15.3. Try Changing uid via ODM on a Separate Fixture

**Perform only on a test directory.** Create another test entry (e.g., `uid=demoodm01`), load it via `findByDn`, edit `@DnAttribute(uid)`, and call `ldapTemplate.update`. Re-read both old and new DNs.

To observe the risks clearly, also record:

- `entryUUID`/operational metadata before and after, if the server grants read access.
- Any attributes managed by another system that the ODM entity does not map.
- `member` state in referencing groups.
- Server logs showing which LDAP operations were actually sent.

With a version implementing the noted `update(Object)` Javadoc, you may observe **Delete/Add** rather than Modify DN. When recreation fails, a recovery plan is needed; do not run destructive failure tests on real data.

### 15.4. Try Changing uid via Modify DN

For comparison, create another fixture `uid=demorename01`, then call:

~~~java
Name oldDn = LdapNameBuilder.newInstance("ou=people")
        .add("uid", "demorename01")
        .build();
Name newDn = LdapNameBuilder.newInstance("ou=people")
        .add("uid", "demorename02")
        .build();

ldapTemplate.rename(oldDn, newDn);
~~~

Re-read the target DN and inspect server logs: expect the LDAP **Modify DN** execution path. Compare operational attributes, group references, permissions, and results against ODM `update`.

### 15.5. Try Moving OUs

With `uid=demomove01`:

~~~java
Name from = LdapNameBuilder.newInstance("ou=people")
        .add("uid", "demomove01")
        .build();

Name to = LdapNameBuilder.newInstance("ou=staff")
        .add("uid", "demomove01")
        .build();

ldapTemplate.rename(from, to);
~~~

Success depends on `ou=staff` existing, ACL permissions in both branches, and server support for moves within the same naming context. Never assume moves across different LDAP servers are supported.

## 16. Integration Testing Real Behavior

Unit tests with mocks can prove a service calls `ldapTemplate.rename(...)` or `ldapTemplate.update(...)`, but **cannot** prove the LDAP server renamed the entry or preserved data. Therefore, integration tests against a real or embedded directory are required.

### 16.1. Explicit Rename Test

~~~java
import static org.junit.jupiter.api.Assertions.*;

import javax.naming.Name;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

@SpringBootTest
class RenameMoveIntegrationTest {

    @Autowired
    LdapTemplate ldapTemplate;

    @Test
    void explicitRenameMovesEntryToNewDn() {
        // Fixture uid=demorename01 is created before each test,
        // uid=demorename02 does not yet exist.
        Name from = LdapNameBuilder.newInstance("ou=people")
                .add("uid", "demorename01")
                .build();
        Name to = LdapNameBuilder.newInstance("ou=people")
                .add("uid", "demorename02")
                .build();

        assertNotNull(
                ldapTemplate.findByDn(from, DirectoryPerson.class));

        ldapTemplate.rename(from, to);

        DirectoryPerson moved =
                ldapTemplate.findByDn(to, DirectoryPerson.class);

        assertNotNull(moved);
        assertEquals("demorename02", moved.getUid());
        assertEquals(to, moved.getDn());
        // Additionally verify the source DN via LDAP lookup/server search
        // and clean up the fixture after the test.
    }
}
~~~

On a specific directory, also verify whether the old `uid` remains as a secondary value. If the directory retains both values and a `String` mapping cannot express multi-valued attributes, add verification at the LDAP attribute layer.

**Fixture requirement:** each test must be independent with setup/cleanup. Avoid running the same fixed ID repeatedly on an unreset directory.

### 16.2. Essential Test Matrix

| Scenario | Expectation / what to verify |
| --- | --- |
| Edit `title`, `@DnAttribute` unchanged | `update` modifies attribute; DN stays unchanged. |
| Edit `uid` with `@DnAttribute(index=0)` | Recomputed DN differs from `@Id`; verify update path and surviving data. |
| `@DnAttribute` missing `index` | Do not expect ODM to compute full DN for Move; test version behavior. |
| Change `uid` and manually overwrite `@Id` before update | Not a safe rename technique; must detect inconsistent state. |
| Rename `uid` to an already existing DN | Conflict; check whether source DN remains or is lost per actual operation, and recover if needed. |
| Explicit rename to new name | Entry readable at target DN; source DN gone. |
| Move to non-existent OU | Operation fails; parent OU is not auto-created. |
| Move across naming context / server | Verify server limits; do not assume success. |
| Rename without proper permissions | Returns ACL error; do not escalate permissions just to pass tests. |
| ODM update taking unbind/bind path without Delete permission | Can fail even when Modify permission exists. |
| Change DN of entry with children | Check subtree support, Rename behavior, and Delete limits. |
| Group referencing source DN | Read `groupOfNames.member` after rename; do not assume auto-update. |
| Operational attributes | Compare before/after; do not assume Delete/Add preserves metadata. |
| Old/new RDN values | Check `uid` on server, multi-value behavior, and `deleteOldRDN` policy. |
| Two concurrent rename requests | Server handles conflict; service has reconciliation logic and avoids blind retries. |
| Network error after operation | Verify LDAP state before retrying, because the response may have been lost. |
| TLS certificate error | Never downgrade to plaintext LDAP. |
| `Repository.save` with entity whose DN changed | Verify exact execution path in your Spring Data LDAP version. |

## 17. Error Handling and Controlled Recovery

Several LDAP result codes may arise during Rename/Move or ODM updates:

| Error code / group | Common meaning | Handling |
| --- | --- | --- |
| `noSuchObject (32)` | Source DN or target parent OU does not exist. | Verify exact DN, base, and current state. |
| `invalidDNSyntax (34)` | Syntactically invalid DN/RDN. | Construct DNs using standard APIs; validate input. |
| `insufficientAccessRights (50)` | Bind account lacks Modify DN or Delete/Add permissions. | Check ACLs for the exact operation; do not escalate privileges. |
| `namingViolation (64)` | Target RDN/location violates naming/schema rules. | Check `objectClass`, parent, and naming policies. |
| `objectClassViolation (65)` | Data missing mandatory attributes or violates schema. | Check `cn`/`sn` and other attributes. |
| `notAllowedOnNonLeaf (66)` | Deleting an entry with children is forbidden. | Never delete subtrees arbitrarily. |
| `notAllowedOnRDN (67)` | Prohibited modification of an attribute used in the RDN. | Use Modify DN appropriately for the use case. |
| `entryAlreadyExists (68)` | Target DN already exists. | Return HTTP 409 / conflict; do not overwrite. |
| `affectsMultipleDSAs (71)` | Operation spans multiple directory system agents. | Design dedicated migration/reconciliation. |
| TCP/TLS/timeout without `LDAPResult` | Unknown whether server received/executed the operation. | Check actual state before retrying. |

When a Rename/Move or Delete/Add sequence errors **after the first step may already have completed**, you cannot rely solely on a Java exception to assert the directory remains in its original state. The recovery procedure should:

1. Record request ID, loggable source/target DNs, and business intent.
2. Re-read both source DN and target DN with an appropriate account.
3. Verify attributes that must be preserved, key operational attributes, and group references.
4. Distinguish "not executed" from "executed but response lost."
5. Retry only after confirming the operation is still needed; guard against collisions.
6. If data diverged, follow an approved repair/backup procedure.
7. Never return 200 or report "rename succeeded" without verification evidence.

## 18. Security and Business Consistency

### 18.1. Never Let HTTP Callers Pick Arbitrary DNs

APIs should accept `oldUid`, `newUid`, or a validated organizational code. Never let clients send raw payloads like:

~~~json
{
  "sourceDn": "uid=lan,ou=people,dc=example,dc=org",
  "targetDn": "uid=lan,ou=admins,dc=example,dc=org"
}
~~~

Such a payload could attempt to move a user into a sensitive branch. **The server** must derive the target OU from business rules and enforce authorization; LDAP ACLs serve as an additional control layer.

### 18.2. DN Escaping Differs from LDAP Filter Escaping

- Use `LdapNameBuilder`/`LdapName` for `uid=...` names, following RFC 4514 DN rules.
- Use `LdapQueryBuilder` and `EqualsFilter` when searching entries by UID from HTTP requests, following RFC 4515.
- Never build DNs or filters by concatenating untrusted input strings; prevent injection and out-of-scope operations.

~~~java
LdapQuery query = LdapQueryBuilder.query()
        .base("ou=people")
        .where("objectClass").is("inetOrgPerson")
        .and("uid").is(inputUid);
~~~

### 18.3. Restrict Permissions and Protect Connections

- Use **LDAPS** or **StartTLS established before Simple Bind**, validating CA/certificates and hostnames.
- Store LDAP service account credentials in a secret manager or environment variables, never committed to code.
- Separate Search/Modify accounts from accounts holding Rename/Delete/Add privileges whenever possible.
- Never expose Bind DN, passwords, ACLs, stack traces, or sensitive personal data in HTTP responses.
- When DN changes affect groups/ACLs, do not assume effects can be rolled back by `@Transactional`.
- Even if configured, Spring LDAP **compensating transactions** only attempt best-effort undo—they do not provide cross-system isolation or atomicity.
- If the LDAP server uses operational attributes (`entryUUID`, `createTimestamp`...), request/log only permitted values; some attributes cannot be modified by clients.

## 19. Practice Exercises

**Exercise 1 – Analyze the two update branches.** For `uid=lan`, change `title` and call `ldapTemplate.update`. Then reset the fixture, change `uid`, and call `update`. Record the actual LDAP operations received by the server in test logs and explain the difference.

**Exercise 2 – Verify index ordering.** Create an entity with `@DnAttribute(value="uid", index=1)` and `@DnAttribute(value="ou", index=0)` under `@Entry(base="ou=people")`. Predict the DN when `department` changes from `engineering` to `sales`. Explain why the parent OU must exist.

**Exercise 3 – Secure configuration.** Write `RenameUidRequest` and a policy allowing only admins to rename `uid` within `ou=people`. If an HTTP client supplies an unfamiliar target OU, the API must reject it before calling LDAP.

**Exercise 4 – Compare Move approaches.** Test `LdapTemplate.rename` versus `LdapTemplate.update` changing DNs on two separate fixtures. Compare `entryUUID`/metadata, `uid` values, and group references. Describe cases where Delete/Add is riskier than Modify DN.

**Exercise 5 – Concurrency.** Send two concurrent requests changing `uid=lan` to two different values. Discuss how the second request could encounter `noSuchObject` or a conflict, and how to inspect state before retrying.

**Exercise 6 – Referentials.** After a Rename, find groups whose `member` points to the old DN. Propose a selective update approach and test your test directory's referential integrity.

## 20. Self-Review Questions

1. Why does changing `title` not change the DN, whereas changing a `uid` annotated with `@DnAttribute` can?
2. What does `@Id` store, and why should you keep a copy of `oldDn` before modifying the entity?
3. Why does every `@DnAttribute` used for automatic DN computation need an `index`?
4. Does `@DnAttribute` automatically skip saving the corresponding LDAP attribute? When should you use `@Transient`?
5. According to `LdapTemplate.update(Object)` Javadoc, what happens when the newly computed DN differs from `@Id`?
6. Why should "ODM auto-move" not be understood as "atomic LDAP Modify DN"?
7. Why can Delete/Add lose operational attributes or fail mid-way?
8. What advantages does `LdapTemplate.rename(oldDn, newDn)` offer when you genuinely want to rename an entry?
9. Does Rename automatically update all `groupOfNames.member` values across all servers?
10. Why should you re-read the entity after calling `rename` explicitly?
11. Why should `repository.save` not be treated as a guaranteed Rename without testing your version?
12. How is an entry with child entries affected if ODM moves it via Delete/Add?
13. After a timeout error, why must you re-read the source/target DNs before retrying?
14. Why should a REST API never accept arbitrary DNs from clients?
15. In a large system, when does choosing an immutable ID as the RDN help reduce risk?

**Key takeaway:** a `@DnAttribute` field is not just Java data; it can define **the entity's location in LDAP**. `LdapTemplate.update(entity)` may enter a **delete-old-entry then create-new-entry** branch when the recomputed DN differs from `@Id`, whereas `LdapTemplate.rename(oldDn, newDn)` explicitly performs an LDAP Rename/Modify DN. To rename or move OUs safely, verify mappings, ACLs, schemas, group references, permissions, and actual directory results instead of just changing a field and calling `save`.

### References

- [Spring LDAP – Object-Directory Mapping (ODM)](https://docs.spring.io/spring-ldap/reference/odm.html): `@DnAttribute`, `@Entry(base)`, `@Id`, and computed DNs for updates.
- [Spring LDAP – LdapOperations API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapOperations.html): exact specification of `update(Object)`, `rename`, and `modifyAttributes`.
- [Spring LDAP – LdapTemplate API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html): Rename/Modify/ODM with LDAP.
- [Spring LDAP – DnAttribute Annotation API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/odm/annotations/DnAttribute.html): `String` type, `index`, and DN computation.
- [Spring LDAP – Basic Usage](https://docs.spring.io/spring-ldap/reference/spring-ldap-basic-usage.html): differences among `rename`, `rebind`, and `modifyAttributes`.
- [Spring Data LDAP – Reference](https://docs.spring.io/spring-data/ldap/reference/): repositories and ODM integration.
- [RFC 4511 – LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511): LDAP Modify DN, result codes, and protocol constraints.
- [RFC 4512 – LDAP: Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512): DIT structure, DNs, schema, and objectClass.
- [RFC 4514 – LDAP: String Representation of Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514): DN/RDN syntax and escaping.
- [RFC 4515 – LDAP: String Representation of Search Filters](https://www.rfc-editor.org/rfc/rfc4515): filter escaping when searching for entries.
