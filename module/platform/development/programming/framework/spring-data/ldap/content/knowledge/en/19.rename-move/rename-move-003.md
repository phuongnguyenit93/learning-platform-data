# Server Conditions Allowing Moves Within or Across a Branch

In **Spring Data LDAP**, each entry is identified by a **Distinguished Name (DN)** and resides at a specific position in the **Directory Information Tree (DIT)**. When a user changes departments, a group moves to another OU, or the directory structure is reorganized, the application may need to **rename or move an entry**. LDAP provides the **Modify DN** operation for this purpose; in Spring LDAP, it is typically invoked via `LdapTemplate.rename(oldDn, newDn)`.

However, a syntactically valid target DN is not enough for the server to agree to a move. The outcome depends on **naming context boundaries**, the server managing both branches, account permissions, schema/naming rules, existence of the target parent, and whether the server supports moving an entire subtree. This is also why the same `rename` call may succeed between two OUs yet fail when moving to a different suffix or LDAP server.

This lesson helps you:

- Distinguish between **renaming an RDN**, **changing parent within a naming context**, **moving across naming contexts**, and **moving across DSAs/servers**.
- Understand LDAP **Modify DN** requirements per RFC 4511 and the role of `newSuperior`.
- Verify parent, target DN, schema, ACLs, subtree, and server capabilities before moving.
- Use `LdapTemplate.rename` with properly base-relative DNs in a Spring Data LDAP application.
- Design verification and safe handling when the server rejects a move or the client loses the response.

## 1. What Is a Branch in the DIT?

Suppose an LDAP server serves the naming context `dc=example,dc=org`:

```text
dc=example,dc=org
├── ou=people
│   ├── uid=lan
│   └── uid=minh
├── ou=staff
│   └── uid=mai
├── ou=contractors
└── ou=groups
    └── cn=backend
```

In this diagram:

- Lan's entry has **DN** `uid=lan,ou=people,dc=example,dc=org`.
- Lan's **RDN** is `uid=lan`.
- Lan's **Parent DN** is `ou=people,dc=example,dc=org`.
- `ou=people` and `ou=staff` are two different **branches** within the same naming context `dc=example,dc=org`.

Hierarchically, moving Lan from `ou=people` to `ou=staff` changes the **parent DN**. Merely editing an LDAP `ou` attribute on Lan (if the entry has that attribute) does **not** move Lan in the DIT. To change the named position, you need **Modify DN** or a directory-supported migration workflow.

### Three Concepts Not to Conflate

| Concept | Example | Meaning |
| --- | --- | --- |
| **Branch / OU** | `ou=people,dc=example,dc=org` | A logical subtree within the DIT |
| **Naming context (suffix)** | `dc=example,dc=org` | Root of a namespace published or managed by a DSA |
| **DSA (Directory System Agent)** | An LDAP service serving one or more naming contexts | Server/unit processing LDAP operations for the data partition it manages |

One naming context can contain multiple OUs. One server can publish **multiple** naming contexts; two different LDAP addresses may point to two servers or to the same cluster. **Sharing an endpoint** does not prove all branches can move into each other; likewise, two OUs sharing a domain component DN do not guarantee the same backend/DSA executes Modify DN.

## 2. Four Rename and Move Scenarios

### 2.1. Renaming RDN, Keeping the Parent

```text
Before: uid=lan,ou=people,dc=example,dc=org
After:  uid=lan.nguyen,ou=people,dc=example,dc=org
```

This is a **rename** under the same parent: only the RDN changes from `uid=lan` to `uid=lan.nguyen`. The server must permit the name change, the new RDN must not collide with another entry under `ou=people`, and the renamed entry must remain valid under schema/naming rules.

### 2.2. Moving to Another Branch Within the Same Naming Context

```text
Before: uid=lan,ou=people,dc=example,dc=org
After:  uid=lan,ou=staff,dc=example,dc=org
```

This is a **move**: RDN `uid=lan` stays the same, while the parent changes from `ou=people` to `ou=staff`. In LDAP Modify DN, changing the parent is expressed via **`newSuperior`**. On supporting servers with proper permissions, this is the standard branch move case.

**Note:** even though both branches share suffix `dc=example,dc=org`, the server may still reject the move due to ACLs, naming structure, entry type, or subtree move limits.

### 2.3. Moving to a Different Naming Context on the Same Endpoint

```text
Before: uid=lan,ou=people,dc=example,dc=org
After:  uid=lan,ou=people,dc=archive,dc=org
```

The two DNs belong to two different **naming contexts**. Even when an LDAP server publishes both `dc=example,dc=org` and `dc=archive,dc=org`, **there is no guarantee** it permits a Modify DN to move an entry between those two namespaces. The two suffixes may belong to separate backends, storage policies, or administrative boundaries.

To know whether such a move works, you must verify the capabilities and limitations **specific to the directory server, version, and configuration**. If the server forbids it, the application needs a purposefully designed data migration workflow rather than blindly constructing the target DN and calling `rename`.

### 2.4. Moving to Another DSA or LDAP Server

```text
LDAP server A                         LDAP server B
dc=example,dc=org                     dc=partner,dc=org
└── ou=people                          └── ou=people
    └── uid=lan  --(want to move)-->       └── uid=lan
```

**Standard Modify DN is a single LDAP operation sent to one server**, not a distributed transaction command that automatically transfers an entry between two servers. RFC 4511 defines the result code **`affectsMultipleDSAs (71)`** when an operation spans multiple DSAs and the server cannot perform it. The system may also return a referral or another error depending on configuration.

If the target is managed by another DSA, a common approach is a **controlled data migration workflow**: read transferable attributes, create the entry at the target according to the target schema, verify, update references, and only handle the source entry once business conditions are met. This approach is **not inherently atomic** and may require admin tooling or vendor-specific APIs.

## 3. How Does Modify DN Work Per RFC 4511?

LDAP **ModifyDNRequest** has four key fields:

| Protocol field | Purpose | Example |
| --- | --- | --- |
| `entry` | Current DN to change | `uid=lan,ou=people,dc=example,dc=org` |
| `newrdn` | New RDN of the entry | `uid=lan` or `uid=lan.nguyen` |
| `deleteoldrdn` | Whether to delete old RDN attribute values no longer needed for the new RDN | `TRUE` / `FALSE` |
| `newSuperior` | DN of the **target parent**, included only when changing parents | `ou=staff,dc=example,dc=org` |

Example **moving branches while keeping the RDN**:

```text
entry        = uid=lan,ou=people,dc=example,dc=org
newrdn       = uid=lan
newSuperior  = ou=staff,dc=example,dc=org
deleteoldrdn = true
```

Example **renaming RDN within the same branch**:

```text
entry        = uid=lan,ou=people,dc=example,dc=org
newrdn       = uid=lan.nguyen
newSuperior  = (not sent; parent stays unchanged)
deleteoldrdn = true
```

When `deleteoldrdn=true`, the server attempts to remove **old RDN attribute values** no longer needed for the new name. When `false`, the old value is typically kept as a regular attribute value. For example, after renaming `uid=lan` to `uid=lan.nguyen` with `false`, `uid` may hold both values if the schema allows. Do not assume this flag is merely cosmetic: it changes data on the entry.

According to RFC 4511, a successful Modify DN on an entry with children also updates the DNs of **descendants** accordingly. However, a specific server may **not support certain rename/move types**, especially involving subtrees, backend boundaries, or naming contexts; therefore server capability conditions must be checked beforehand.

### Separating Modify DN from Regular Modify

| Need | Appropriate operation |
| --- | --- |
| Change `mail`, `description`, or `telephoneNumber` attribute | LDAP **Modify** |
| Change `uid` used as the RDN | **Modify DN**, considering impact on RDN attributes |
| Move entry from `ou=people` to `ou=staff` | **Modify DN** with new parent |
| Create a new entry at a non-existent DN | LDAP **Add** |
| Delete source entry after a separate data migration | LDAP **Delete** inside a controlled workflow |

Using `LdapTemplate.modifyAttributes` to update an `ou` field on an entry cannot change that entry's parent DN.

## 4. Condition 1: The Server Actually Manages Both Source and Target

For a Modify DN to succeed, the receiving server must be able to handle both the **source DN** and **target parent** within the namespace it manages, and must support that kind of move.

### 4.1. Identifying the Naming Contexts of Both DNs

**Root DSE** is the special entry at the empty DN `""`. Many directories publish the `namingContexts` attribute to advertise the suffixes served by the server:

```text
dn: (empty)
namingContexts: dc=example,dc=org
namingContexts: dc=archive,dc=org
```

You can use an LDAP inspection tool to read the Root DSE, for instance in a test environment allowing anonymous access:

```bash
ldapsearch -x \
  -H "ldaps://directory.example.org:636" \
  -b "" -s base "(objectClass=*)" namingContexts
```

If the server disallows anonymous reads of this information, bind with an appropriate account over a secure channel per system policy. **A `LdapContextSource` connection configured with its own base DN cannot necessarily read the Root DSE by looking up an empty relative DN**, because the empty DN then points to the context's base itself. Use a root-context Root DSE query or proper admin tools.

**Seeing both naming contexts in the output does not mean you can move between them.** It only indicates that the server advertises two namespaces; cross-suffix Modify DN capability must be verified against the actual directory documentation and behavior.

### 4.2. Backend Boundaries, Referrals, and DSAs

Some deployments partition a directory across multiple backends, partitions, referrals, or DSAs. When moving an entry:

- The server may recognize the target DN yet **forbid** moving data between two backends.
- The server may return a **`referral`** pointing the client to another server; a referral **does not automatically execute** a cross-server move transaction.
- The server may return `affectsMultipleDSAs (71)`, `unwillingToPerform (53)`, or another error when the move exceeds its scope of management.
- Server replication modes and multi-master policies may restrict or affect when new DNs become visible across replicas.

Therefore, saying "both branches are on the same host" is **not enough** to decide whether `rename` will work. You must check **the server's management scope**, **supported features**, and **backend configuration**.

## 5. Condition 2: Source DN, Target Parent, and Tree Position Are Valid

### 5.1. Source Entry Must Exist and Match the Exact DN

LDAP can contain the same RDN `uid=lan` in multiple branches:

```text
uid=lan,ou=people,dc=example,dc=org
uid=lan,ou=contractors,dc=example,dc=org
```

Thus, querying by `(uid=lan)` **does not replace** determining the exact source DN. Before moving, verify the selected DN is indeed the intended entry, especially in applications with multiple OUs or multiple naming contexts.

### 5.2. Target Parent Must Exist

Moving from `ou=people` to `ou=staff` requires `ou=staff,dc=example,dc=org` to exist and allow appropriate child entries. If the target parent does not exist, the server may return `noSuchObject (32)`.

**Modify DN does not auto-create parent branches.** You cannot request moving Lan to `ou=new-department,dc=example,dc=org` when the target OU does not exist and expect the server to create that OU for you.

### 5.3. Target DN Must Not Collide

If `uid=lan,ou=staff,dc=example,dc=org` already exists, moving another entry to this exact DN typically returns `entryAlreadyExists (68)`. RDNs only need to be unique **under the same parent**, so `uid=lan` under `ou=people` and `uid=lan` under `ou=staff` can coexist prior to a move.

Never "resolve" a collision by deleting the target entry without verifying data ownership and identity; clearly decide whether they are two distinct entities, a merge, or a rename per business policy.

### 5.4. Do Not Create a Tree Cycle

An entry cannot be moved **into its own subtree**, as that would create a circular parent–child relationship.

```text
ou=engineering,dc=example,dc=org
└── ou=teams
    └── cn=backend

Wrong: moving ou=engineering under cn=backend
       because backend is already a descendant of engineering.
```

The target must not be the source entry itself or a descendant of the source if the move creates a cycle; the server may return an error such as `loopDetect (54)` or an implementation-specific error.

## 6. Condition 3: Schema, RDN, and DIT Structure Must Permit It

The LDAP schema determines not only which attributes are allowed, but can also constrain **names** and **entry types** at the target location. Example:

```ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Nguyen Thi Lan
sn: Nguyen
```

A rename or move may be rejected because:

- The new RDN uses an attribute incompatible with the server's naming rules.
- Replacing `uid=lan` with `cn=...` results in an entry that violates schema or naming restrictions.
- The target parent only permits specific child entry types per **name form**, **DIT structure rule**, or custom configuration.
- RDN attributes after applying `deleteoldrdn` violate mandatory/single-value attributes or schema constraints.
- Business policies or overlays/server plugins disallow moving certain system entries or protected branches.

Not all LDAP servers use or enforce the same set of DIT structure rules; inspect the **specific server's** schema and configuration. A syntactically valid move **does not equal** a schema-valid move.

| Check item | Specific question |
| --- | --- |
| `objectClass` | Is an `inetOrgPerson` entity allowed under the target parent? |
| RDN | Is `uid=...` allowed as the naming attribute in the target branch? |
| MUST attributes | Are all mandatory values still present after the rename? |
| Stable identifier | Do external systems store the old DN as a reference key? |
| Parent restrictions | Are there special naming rules or policies for the target OU? |

## 7. Condition 4: Permissions at Both Source and Destination

LDAP servers enforce Modify DN via **ACLs and custom policies**. An account with read access on the source is not automatically permitted to move it; even an account allowed to edit the `mail` attribute may not have permission to rename the entry.

For parent-changing operations, the server usually requires the principal to hold **appropriate permissions on the source entry/parent and the target parent**. Some directories model this as permission to delete the old name and add the new name; others have dedicated permissions for **rename**, **move**, **write DN**, or RDN attributes. No single ACL formula applies universally across all servers.

For example, a service account allowed to:

```text
READ  ou=people,dc=example,dc=org
WRITE mail of users under ou=people
READ  ou=staff,dc=example,dc=org
```

may **still be rejected** when calling `rename` to move a user to `ou=staff`, because it lacks permission to move/write child entries at the destination.

Before granting additional permissions, confirm whether the business requirement genuinely needs a move or just updating a `department` attribute. Grant least-privilege access on approved branches, test separately with application and admin accounts, and use **LDAPS or StartTLS with valid certificate verification**.

## 8. Condition 5: Server Support for Moving Entries with Children

### 8.1. Moving a Leaf Entry

A user entry `uid=lan` is normally a **leaf entry**, with no descendants. Moving such an entry between OUs is generally simpler, provided all other DN/schema/permission/server conditions are met.

### 8.2. Moving a Subtree

Suppose:

```text
dc=example,dc=org
└── ou=engineering
    ├── ou=platform
    │   └── uid=an
    └── ou=qa
        └── uid=mai
```

You want to move `ou=engineering` under `ou=departments`:

```text
Before:
  uid=an,ou=platform,ou=engineering,dc=example,dc=org

After:
  uid=an,ou=platform,ou=engineering,ou=departments,dc=example,dc=org
```

A successful Modify DN on the subtree root causes **the DNs of all descendants to change along the new name path**. However:

- The directory server may **restrict** moves on non-leaf entries, moves across partitions, or the number of descendants.
- Permissions on source/subtree and destination may be more complex than moving a single leaf entry.
- Applications/caches holding DNs of individual child entries must recognize the new DNs.
- DN references **outside** the subtree are not updated by default.
- When other replicas observe the new DNs depends on directory replication behavior.

Never move a large branch directly in production just because a leaf-entry move succeeded. Test with a subtree of comparable depth, size, and entry types, monitor server limits, and design a recovery plan.

## 9. Spring LDAP: Moving Between Two OUs in the Same Naming Context

### 9.1. Example Setup

Suppose the application configures `LdapContextSource` with:

```text
LDAP URL : ldaps://directory.example.org:636
Base DN  : dc=example,dc=org
Bind DN  : uid=service-writer,ou=services,dc=example,dc=org
```

Both OUs `ou=people` and `ou=staff` exist under that base DN; the service account has appropriate move permissions. You want to move Lan's entry from `people` to `staff` while keeping `uid=lan`.

### 9.2. Using `LdapTemplate.rename`

```java
import javax.naming.Name;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public class DirectoryMoveService {
    private final LdapTemplate ldapTemplate;

    public DirectoryMoveService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void moveLanToStaff() {
        // Both DNs are relative to base dc=example,dc=org.
        Name source = LdapNameBuilder.newInstance("ou=people")
                .add("uid", "lan")
                .build();

        Name target = LdapNameBuilder.newInstance("ou=staff")
                .add("uid", "lan")
                .build();

        ldapTemplate.rename(source, target);
    }
}
```

This is a readable call expressing a **Modify DN** intent on the directory. Through JNDI/Spring LDAP APIs, the DN change can be translated into Modify DN, yet **target name, base scope, permissions, and server capabilities still determine the outcome**.

`LdapNameBuilder` escapes RDNs properly per DN syntax when `uid` contains special characters. Do not build DNs by concatenating `"uid=" + input + ",ou=people"`, and do not use **LDAP filter** escaping rules in place of **DN** escaping rules.

### 9.3. Renaming an RDN Within the Same OU

```java
Name source = LdapNameBuilder.newInstance("ou=people")
        .add("uid", "lan")
        .build();

Name target = LdapNameBuilder.newInstance("ou=people")
        .add("uid", "lan.nguyen")
        .build();

ldapTemplate.rename(source, target);
```

In this scenario, the parent does not change. After renaming, verify the `uid` attribute and the keep/delete policy for the old RDN; `LdapTemplate.rename(Name, Name)` does not expose `deleteoldrdn` as a direct parameter. If business logic strictly depends on this setting, verify how the JNDI provider and server handle it or use an appropriate controlled API.

### 9.4. Why Not Pass a DN from Another Naming Context in the Example Above?

With a `ContextSource` configured with base `dc=example,dc=org`, DNs in calls are interpreted relative to that base. A DN belonging to `dc=archive,dc=org` **cannot** simply be substituted into `target` as if it were a normal sub-branch under `dc=example,dc=org`.

If the system needs to operate across naming contexts, revisit how contexts and DNs are constructed, and **verify the server supports moving across those namespaces**. Constructing valid DNs in Java is necessary, but it does not grant a server the ability to move entries between two DSAs.

## 10. Spring Data LDAP ODM and Repository Implications

Suppose an entity is mapped as follows:

```java
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.DnAttribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=people",
    objectClasses = {"top", "person", "organizationalPerson", "inetOrgPerson"}
)
public class Person {
    @Id
    private Name dn;

    @DnAttribute(value = "uid", index = 0)
    private String uid;

    @Attribute(name = "cn")
    private String fullName;

    @Attribute(name = "sn")
    private String surname;

    public Person() {}
    // Getters/setters per the application's entity conventions.
}
```

Here `@Id Name dn` represents the **entry's DN**, while `@DnAttribute` describes the RDN value used to establish identity/position. With `@Entry(base = "ou=people")`, the entity is scoped to the `people` branch. If Lan moves to `staff`, the application must review **where repositories search for entries and how entities are mapped**, rather than changing the DN on the server and expecting repositories pinned to `people` to still find Lan.

In Spring LDAP ODM, an entity update path may reconstruct the DN from `@DnAttribute`. Depending on the version/API, when the DN changes, an ODM update operation may perform a **delete of the old entry and create of a new entry** rather than an explicit Modify DN. Therefore:

- When the business intent is rename/move, **use `LdapTemplate.rename` explicitly** whenever the server allows Modify DN.
- After moving, re-read the entry at the new DN, update `@Id Name dn` on any held object, and check the appropriate repository/base.
- Do not assume `repository.save(person)` after editing a DN field guarantees an atomic branch move.
- For entities whose OU can change by business rules, consider designing mapping/search bases so they are not rigidly tied to a single old OU.

An entry's `objectClass` and schema do not automatically change just because its DN changed. If the target parent requires a different entry type, design a data conversion and verify the specific schema—do not treat Modify DN as a way to bypass constraints.

## 11. DN References, ACLs, and Post-Move Effects

A group might contain:

```ldif
dn: cn=backend,ou=groups,dc=example,dc=org
objectClass: groupOfNames
cn: backend
member: uid=lan,ou=people,dc=example,dc=org
```

When Lan moves to `ou=staff`, the `member` value may still hold the **old DN**. Some directories have mechanisms that automatically update DN references, but they must be enabled/configured and are **not guaranteed universally** across all servers.

Places to verify after a move:

| DN-dependent place | Consequence if old DN remains |
| --- | --- |
| `member`/`uniqueMember` on groups | Group references an entry no longer at that DN |
| `manager` or other DN reference attributes | Reporting/application relationships may break |
| ACLs written against DNs or subtrees | Entry's effective permissions under the new OU may differ |
| Application caches, audit records, sync configs | Lookups/syncs using the old DN fail |
| Repositories with fixed `@Entry(base=...)` | Cannot see the entry that left the original branch |
| LDAP replicas | May temporarily observe inconsistent state during replication |

**Access permissions can change when an entry changes parent**, because many ACL policies depend on subtree location. An account that could read Lan under `ou=people` may lose read access under `ou=staff`; conversely, write permissions may also change. Never evaluate a move solely by the success code of a single request.

## 12. When the Server Disallows Moving Outside a Naming Context

Suppose an entry must move from `dc=example,dc=org` to `dc=archive,dc=org`, but the server rejects Modify DN. Distinguish **moving identity** from **copying data**:

1. **Define scope and goal:** moving a single entry or an entire subtree; must `uid`, DN, memberships, and history be preserved?
2. **Inspect target schema and configuration:** are `objectClass`, MUST/MAY attributes, RDN rules, and the new naming context compatible?
3. **Prepare parent and permissions:** target containers must exist; the writing account must hold permissions on the target directory.
4. **Evaluate transferable data:** separate application attributes from server-managed operational attributes (e.g., `entryUUID`, `modifyTimestamp` if any); attributes like passwords/hashes, ACLs, or account status may be governed by special rules.
5. **Create target records via planned Add:** do not assume copying raw LDIF verbatim is valid. Handle DN collisions, mapping, permissions, and replication if applicable.
6. **Verify data and applications:** check the new DN, group references, repository queries, access permissions, connections, and business outcomes.
7. **Switch traffic and references:** update DN-dependent apps or sync jobs; confirm no remaining traffic relies on the old DN.
8. **Handle source per approved policy:** only delete or disable the source entry after verifying the migration and having a rollback plan.

This is a **multi-step workflow**, not a single Modify DN. If source and target are managed by two independent DSAs, do not expect a standard LDAP transaction to roll back Add, reference updates, and Delete together. For authentication data or authorization groups, prefer vendor-supported migration tools/APIs, as certain attributes cannot be copied directly.

## 13. Diagnosing Rejected `rename` Calls

| Common LDAP result code | Move-related meaning | What to check |
| --- | --- | --- |
| `noSuchObject (32)` | Source DN or target parent not found | Base DN, naming context, parent, referral |
| `entryAlreadyExists (68)` | Target DN already has an entry | Target RDN, collision with existing entry |
| `insufficientAccessRights (50)` | Insufficient rename/move permissions | ACLs on source, source parent, target parent |
| `namingViolation (64)` | RDN or naming location is invalid | Name form, DIT structure, RDN value |
| `objectClassViolation (65)` | Entry after move violates schema | `objectClass`, mandatory attributes, target schema |
| `notAllowedOnRDN (67)` | Operation affecting RDN is disallowed | RDN value, server constraints |
| `notAllowedOnNonLeaf (66)` | Server rejects operation on entry with children | Subtree move support/limitations |
| `affectsMultipleDSAs (71)` | Change crosses multiple DSA boundaries | Data partitioning, referrals, source/target servers |
| `referral (10)` | Server redirects request elsewhere | Server boundaries and referral handling policy |
| `unwillingToPerform (53)` | Server refuses due to policy/implementation limit | Server logs, subtree/backend limits, custom rules |
| `loopDetect (54)` | Risk of creating a cycle on referral/move | Do not place target parent inside source subtree |

Result codes in this table are **diagnostic indicators**, not a mandatory one-to-one mapping table: different servers may reject the same situation with different codes. Spring LDAP/JNDI may also translate LDAP codes into Java exceptions. When logging, store only **enough DN information for diagnostics** per your system's data policy; never log passwords or sensitive attributes.

### 13.1. Lost Response Does Not Guarantee Failure

Suppose `rename(oldDn, newDn)` was sent to the server, but the client lost the connection before receiving the response. You cannot deduce that the operation was not applied. Before retrying:

- Check whether the **source DN** still exists.
- Check whether the **target DN** exists and holds the expected entry; if the directory provides a persistent entry identifier, use it to reconcile.
- Check **DN references** used in groups or applications.
- Only decide to retry, recover, or investigate further after determining the current state.

Blindly retrying may cause the second attempt to report `noSuchObject` on the old DN or `entryAlreadyExists` on the new DN, even though the first attempt actually succeeded.

## 14. Hands-On Checklist with Spring Data LDAP

In a test LDAP environment, pre-create `ou=people`, `ou=staff`, and three dummy users. Then run the following tests in order:

| Test | Operation | Result to observe |
| --- | --- | --- |
| 1. Rename same parent | `uid=lan` → `uid=lan.nguyen` under `ou=people` | New DN exists, old DN absent; RDN attribute follows policy |
| 2. Move leaf entry | `uid=lan`: `people` → `staff` | Attributes preserved; target ACL policy takes effect |
| 3. Non-existent parent | Move to `ou=missing` | Rejected; parent is not auto-created |
| 4. Duplicate target DN | Move to existing `uid=mai,ou=staff` | Rejected; target entry is not overwritten |
| 5. Missing permissions | Use read-only bind DN | Move rejected per ACL |
| 6. Subtree rename | Move test OU with a few descendants | Verify all child DNs changed if server supports |
| 7. Cyclic move | Place subtree root under its own descendant | Rejected |
| 8. Cross-naming-context | Move across another suffix using test account | Record whether server permits or rejects; do not assume outcome |
| 9. Lost response | Simulate network drop after sending request | Re-read both old DN / new DN before retrying |
| 10. Reference check | A group `member` points to source DN | Verify whether auto-updated and check remediation steps |

Use a **test directory with dummy data** and a service account with controlled permissions. For tests involving subtrees or DN changes, save the initial state so you can restore it; inspect server logs when client-side error details are insufficient.

## 15. Self-Practice Questions

**Question 1.** Lan is moved from `uid=lan,ou=people,dc=example,dc=org` to `uid=lan,ou=staff,dc=example,dc=org`. Is this a rename or a move? Does it cross a naming context?

*Suggested answer:* This is a **move between two parents** within the same naming context `dc=example,dc=org`. Use Modify DN with `newSuperior` set to the target OU when supported by the server and permitted by ACLs.

**Question 2.** A server publishes two naming contexts `dc=example,dc=org` and `dc=archive,dc=org` on the same endpoint. Can we assert that `rename` across the two suffixes will succeed?

*Suggested answer:* **No.** You must check the server/backend/DSA and Modify DN support across naming contexts. Seeing both suffixes in Root DSE only indicates they are published, not that cross-suffix moves are supported.

**Question 3.** An account has permission to edit `mail` for users under `ou=people` but lacks permission to add children under `ou=staff`. Why might `rename` be rejected?

*Suggested answer:* **Modify attribute** and **Modify DN** are distinct operations. A move requires appropriate permissions at both the source and destination per server ACLs.

**Question 4.** When moving `ou=engineering` which has two child OUs, which descendant DNs change if Modify DN succeeds?

*Suggested answer:* The DNs of **all descendants** will have their name suffixes updated according to the new location of `ou=engineering`. Actual execution support and limits depend on the server.

**Question 5.** Group `cn=backend` still has `member: uid=lan,ou=people,...` after Lan moves to `ou=staff`. Can we assume this reference is updated automatically?

*Suggested answer:* **No.** You must verify the directory's referential integrity plugin/overlay or update referencing DNs as part of the business workflow.

**Question 6.** `LdapTemplate.rename` times out before the client receives a response. Should you immediately re-call it with the same old/new DNs?

*Suggested answer:* First **re-read the source and target DNs**; the initial request may have already succeeded. Only retry after determining the actual state.

## 16. Key Takeaways

- **Moving within an OU/same naming context** can typically be performed via LDAP **Modify DN**, though proper permissions, schema, target parent, and server support are still required.
- **Moving across naming contexts** is an important boundary: sharing an endpoint does not guarantee cross-suffix Modify DN support; **moving across different DSAs** may require a dedicated migration workflow.
- Before moving, check **source DN, target parent, DN collisions, DIT cycles, naming rules, ACLs, and subtree constraints**.
- If a subtree Modify DN is accepted by the server, **descendant DNs update accordingly**; `member`/`manager` references and apps storing DNs must be checked separately.
- In Spring LDAP, use `LdapTemplate.rename` for DN change intent. Never assume editing `@DnAttribute` and calling `repository.save` is equivalent to an atomic Modify DN.
- When losing a response or encountering errors, rely on **post-operation directory state** to decide recovery. Never automatically delete the source when moving to another namespace before verifying target data.

**References:**

- [RFC 4511 — Lightweight Directory Access Protocol (LDAP): The Protocol](https://www.rfc-editor.org/rfc/rfc4511): Modify DN section, `newrdn`, `deleteoldrdn`, `newSuperior` fields, and result codes.
- [RFC 4512 — LDAP: Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512): DIT, naming contexts, schema, and DSAs.
- [RFC 4514 — LDAP: String Representation of Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514): DN/RDN syntax and escaping rules.
- [Spring LDAP Reference Documentation](https://docs.spring.io/spring-ldap/reference/): `ContextSource`, `LdapTemplate`, JNDI, and DN operations.
- [Spring Data LDAP Reference Documentation](https://docs.spring.io/spring-data/ldap/reference/): repositories and ODM entity mapping.
