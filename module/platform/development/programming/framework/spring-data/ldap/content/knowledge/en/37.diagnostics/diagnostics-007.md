# DN Changes Break Group Links or References in LDAP

## 1. Why Can Changing a DN Break Existing Links?

In **Spring Data LDAP**, each entry in the directory is identified by a **Distinguished Name (DN)**. The DN represents the entry's position in the directory tree, for example:

~~~text
uid=alice,ou=people,dc=example,dc=org
~~~

Other entries can store this DN as an attribute value to represent relationships. For instance, the `reviewers` group might contain:

~~~ldif
dn: cn=reviewers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfUniqueNames
cn: reviewers
uniqueMember: uid=alice,ou=people,dc=example,dc=org
~~~

If Alice moves from `ou=people` to `ou=contractors`, her new DN becomes:

~~~text
uid=alice,ou=contractors,dc=example,dc=org
~~~

Alice's entry still exists, yet the group's `uniqueMember` value may still point to the old DN. The application finds Alice by her new DN successfully, while membership queries or references from other systems fail.

This is a critical concern when using LDAP as the source of truth for directories, accounts, groups, and authorization. **Changing a DN renames or moves an entry; by default, it does not automatically update every reference across the system.**

This lesson focuses on:

1. Understanding the LDAP **ModifyDN** operation and its impact on DNs.
2. Identifying attributes that can hold DNs such as `member`, `uniqueMember`, `manager`, `owner`, and `seeAlso`.
3. Distinguishing referential integrity behavior across OpenLDAP, Active Directory, and other directories.
4. Using Spring LDAP to rename/move entries and update references in a controlled way.
5. Preserving stable identifiers, handling caches and local replicas, and testing mid-flight rename failures.

> **Principle:** A DN is a mutable hierarchical name. If an application needs to recognize an object across renames, use a directory-provided stable identifier whenever possible, and maintain an explicit strategy for updating DN references.

## 2. DNs, RDNs, and Directory References

### 2.1. Distinguishing DN and RDN

A DN is composed of one or more **Relative Distinguished Name (RDN)** components:

~~~text
uid=alice,ou=people,dc=example,dc=org
|---------| |---------| |-------------|
   RDN 1       RDN 2        RDN 3
~~~

- `uid=alice` is the RDN of Alice's entry within the `people` OU.
- `ou=people` identifies the parent branch.
- `dc=example,dc=org` identifies the naming context.
- A full DN identifies an entry across the directory; relative DNs in the application depend on the `ContextSource` base DN.

When `ContextSource.base=dc=example,dc=org`, Spring LDAP typically accepts relative DNs:

~~~text
uid=alice,ou=people
~~~

Meanwhile, reference attributes such as `member` typically store **full DNs**:

~~~text
uid=alice,ou=people,dc=example,dc=org
~~~

Do not mix these two forms when searching for or updating references.

### 2.2. A Single DN Can Appear in Many Places

Example directory tree:

~~~text
dc=example,dc=org
├── ou=people
│   ├── uid=alice
│   └── uid=bob
├── ou=groups
│   ├── cn=reviewers
│   │   └── uniqueMember: uid=alice,ou=people,...
│   └── cn=developers
│       └── uniqueMember: uid=alice,ou=people,...
└── ou=applications
    └── cn=approval-workflow
        └── manager: uid=alice,ou=people,...
~~~

Alice's DN can be referenced by:

| Attribute | Typical Meaning | Notes |
| --- | --- | --- |
| `member` | Group member | Commonly used with `groupOfNames`; values have DN syntax |
| `uniqueMember` | Group member with optional unique ID | Standard schema uses `NameAndOptionalUID` syntax, not always plain DN |
| `manager` | Entry's manager | Typically a DN-valued attribute |
| `owner` | Entry/object owner | Depends on application schema |
| `seeAlso` | Related entry | May hold one or more DNs |
| `secretary` | Secretary or designated contact | Schema-dependent |
| `memberOf` | Groups containing the user | Typically a server/vendor-managed backlink/operational attribute, not always user-writable |

Beyond standard attributes, applications may define custom attributes holding DNs. Consequently, **you cannot just search `member` and assume you found every reference**. Audit the schema, `objectClass` definitions, and conventions of all directory-consuming applications.

### 2.3. A DN-Valued Attribute Is Not an SQL Foreign Key

LDAP does not enforce full relational foreign-key constraints out of the box. Declaring an attribute with DN syntax only means values are formatted as entry names; it **does not imply the server always checks target entry existence** or automatically rewrites all references on rename.

Some servers offer referential integrity extensions/plugins; some attributes are managed as linked attributes; custom attributes may receive no protection at all. Actual behavior must be verified on your exact directory and schema.

## 3. What Does LDAP ModifyDN Change?

LDAPv3 defines the **ModifyDN** operation to change an RDN and/or move an entry under another parent. Conceptually, the request carries:

- The entry's current DN (`entry`).
- The new RDN (`newrdn`).
- The `deleteoldrdn` flag: whether to delete the old RDN value from its corresponding attribute.
- Optional `newSuperior`: DN of the new parent when moving the entry.

Example:

~~~text
Old DN:
uid=alice,ou=people,dc=example,dc=org

New DN:
uid=alice,ou=contractors,dc=example,dc=org
~~~

This moves the entry from parent `ou=people` to `ou=contractors` while keeping the RDN `uid=alice`.

### 3.1. Changing the RDN Can Also Alter the Naming Attribute

Example UID change:

~~~text
Before:
uid=alice,ou=people,dc=example,dc=org
uid: alice

After:
uid=alice.nguyen,ou=people,dc=example,dc=org
uid: alice.nguyen
~~~

With `deleteOldRDN=true`, the server removes the old RDN value from the corresponding attribute if it is no longer used in the new RDN. With `deleteOldRDN=false`, the old value is retained.

This affects applications searching by `uid`, uniqueness constraints, and attributes dependent on the naming value. If the old UID must remain as an alias, design a dedicated alias attribute consistent with schema and server behavior rather than relying arbitrarily on keeping old RDNs.

### 3.2. Moving an Entry to a New Parent

A ModifyDN operation can include `newSuperior` to specify a new parent. Example:

~~~text
uid=alice,ou=people,dc=example,dc=org
             |
             | ModifyDN / newSuperior
             v
uid=alice,ou=contractors,dc=example,dc=org
~~~

Constraints to verify:

- The target parent must exist and permit Add/ModifyDN.
- The target DN must not collide with an existing entry.
- The server may restrict moves across naming contexts or partitions.
- ModifyDN/rename permissions may differ from ordinary attribute Modify permissions.
- Moving a parent entry changes the DNs of its entire child subtree; verify server support and policy.
- Referrals, replication, and ACLs on both source and destination branches affect the outcome.

Never assume every LDAP server allows moving entries across every OU or naming context. Some environments require creating a copy and deleting the source when moving across partitions/servers; that is a different workflow from a single ModifyDN.

## 4. Why Can Group References Be Lost?

### 4.1. Servers Do Not Automatically Update Every DN-Valued Attribute

Suppose a group has:

~~~ldif
dn: cn=reviewers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfUniqueNames
cn: reviewers
uniqueMember: uid=alice,ou=people,dc=example,dc=org
~~~

After Alice is renamed/moved, you may observe:

~~~text
Alice's entry:
  New DN = uid=alice,ou=contractors,dc=example,dc=org

Group reviewers:
  uniqueMember = uid=alice,ou=people,dc=example,dc=org
~~~

When the application searches for the new DN inside `uniqueMember`, Alice is not found. The old value becomes a **dangling reference**.

This is not necessarily a Spring Data LDAP bug. Spring Data LDAP cannot deduce every attribute across every schema or how external applications expect updates. ModifyDN executes on the directory server; maintaining references depends on server capabilities and configuration.

### 4.2. OpenLDAP: Referential Integrity Overlay

OpenLDAP provides the **`slapo-refint`** (Referential Integrity) overlay, which can be configured to maintain specified DN-valued attributes when entries are renamed or deleted.

Points to know:

- The overlay must be **configured and enabled**; never assume every OpenLDAP instance has it turned on.
- Tracked attributes must be configured per schema and system requirements, e.g., `member`, `manager`, `owner`.
- According to OpenLDAP documentation, attributes in `refint_attributes` must have `distinguishedName` syntax. Standard `uniqueMember` uses `NameAndOptionalUID` syntax, so do not assume `slapo-refint` maintains it identically to `member`; verify support and test on your exact version.
- If the overlay must remove the last value of a required attribute, `refint_nothing` can supply a schema-compliant placeholder value. That is a directory administration decision; never insert fake DNs from application code.
- Permissions and database/backend scope can affect overlay behavior.
- Test behavior across rename, move, and delete on the actual OpenLDAP version.
- Custom DN-valued attributes are not maintained automatically unless included in the overlay configuration.

If `slapo-refint` already updates `member` automatically, the application must not run a blind second pass of replacements. After renaming, **re-read references** to confirm the server handled them properly.

### 4.3. Active Directory: Linked Attributes and Backlinks

Active Directory models certain relationships as **linked attributes**. For example, `member` is the group's forward link and `memberOf` is the directory-maintained backlink.

For attributes with link semantics or appropriate `Object(DS-DN)` syntax, Active Directory tracks values as object references and updates DN representations when the referenced object is renamed or moved. This keeps group memberships like `member` pointing to the object rather than relying on manually maintained DN strings.

However:

- Not every attribute with DN syntax is a linked attribute.
- `manager` or custom attributes must be verified via schema/link metadata and actual AD behavior.
- An attribute whose syntax holds a DN string is not automatically a linked attribute. Check `linkID`/schema metadata or attribute documentation before relying on automatic updates.
- Backlinks like `memberOf` have different read semantics and permissions than forward links.
- Replication, Global Catalog, and domain boundaries affect observed behavior.
- Never transfer AD assumptions onto OpenLDAP or other directories.

**Conclusion:** verify each specific attribute on the server. Do not infer "AD automatically fixes all DN references" merely because `memberOf` works after one rename.

### 4.4. Nested Groups and Multi-Level References

If one group stores the DN of another group, renaming the child group breaks links from parent groups. Example:

~~~text
cn=engineering,ou=groups,...
    member -> cn=developers,ou=groups,...

cn=developers,ou=groups,...
    member -> uid=alice,ou=people,...
~~~

Multiple levels of references may exist. Updating only the groups that directly contain Alice is insufficient if Alice—or a **group entry**—is referenced elsewhere. Inspect all potentially DN-valued attributes, including nested group relationships and custom references.

## 5. Is a DN a Stable Identifier?

**No.** A DN encodes an entry's current tree position, so it changes whenever:

- The RDN changes, e.g., `uid=alice` becomes `uid=alice.nguyen`.
- The OU changes, e.g., `ou=people` becomes `ou=contractors`.
- A parent entry is renamed or moved, shifting the DNs of all descendants.
- The entry moves to another branch in the same naming context.

If an application uses the DN as a local primary key, a rename creates two logical records for the same person or breaks foreign references in local databases.

### 5.1. Prefer Stable Identifiers When Supported by the Server

Some directories provide identifiers stable across renames:

| Directory/Attribute | Description | Notes |
| --- | --- | --- |
| `entryUUID` | Operational attribute defined in RFC 4530 on supporting servers | Not present on every server; must be requested/read per permissions |
| `objectGUID` | Binary identifier standard in Active Directory | Must handle binary representation properly |
| Organization-issued employee ID | Business identifier | Stable only if organizational processes guarantee uniqueness and no reuse |
| DN | Current entry location | Mutable; never treat as an immutable ID |

An internal replica model might store:

~~~text
directory_id: corp-directory
stable_id:    <entryUUID or objectGUID>
current_dn:   uid=alice,ou=contractors,dc=example,dc=org
uid:          alice
last_seen_at: 2026-11-26T10:00:00Z
~~~

On rename, update `current_dn` keyed by the stable ID. Do not create a new user solely because the DN changed. If the directory lacks a stable ID, choose a business key with a strict uniqueness contract or establish a manual reconciliation/matching step.

### 5.2. ODM and Repositories Store the DN in `@Id`

A typical Spring LDAP entity uses:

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
public class PersonEntry {

    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "sn")
    private String surname;

    public PersonEntry() {}

    public Name getDn() { return dn; }
    public void setDn(Name value) { dn = value; }

    public String getUid() { return uid; }
    public void setUid(String value) { uid = value; }

    public String getCommonName() { return commonName; }
    public void setCommonName(String value) { commonName = value; }

    public String getSurname() { return surname; }
    public void setSurname(String value) { surname = value; }
}
~~~

Once the entry has been renamed:

- `findById(oldDn)` no longer finds the entry.
- Java entities loaded before the rename still hold the old DN in their `@Id` field.
- Calling `save(entity)` with the old DN can target the wrong entry or fail.
- The application must re-read using the new DN and update local replicas/caches by stable ID.

Do not expect Spring Data LDAP to automatically patch entities sitting in memory, repository caches, databases, or tokens holding the old DN.

### 5.3. Do Not Confuse ODM Updates with LDAP ModifyDN

Changing `@Id` or `@DnAttribute` fields and calling `save`/`update` should not be treated as equivalent to an LDAP ModifyDN. Spring LDAP API documentation notes that in certain `ObjectDirectoryMapper` update paths, when the recomputed DN differs from the current DN, the implementation may perform an **unbind of the old entry followed by a bind of a new entry**. That differs from a server-side ModifyDN.

Critical difference: an unbind + bind sequence does not necessarily trigger the same referential integrity hooks a server runs upon receiving ModifyDN (`modrdn`). It can also affect operational attributes, auditing, and replication differently. Therefore:

- Use `LdapTemplate.rename(oldDn, newDn)` when the business operation requires a server-processed ModifyDN.
- Only use the ODM update path to change a DN after testing your exact Spring LDAP version's behavior and accepting its consequences.
- Afterward, verify the entry via its stable ID and re-read DN-valued references; never infer referential integrity merely because the method returned without throwing.

See `LdapOperations.update` and `LdapTemplate.rename` in the Spring LDAP documentation listed at the end.

## 6. Performing Renames/Moves with Spring LDAP

### 6.1. Building DNs with `LdapNameBuilder`

Assume `ContextSource.base=dc=example,dc=org`. Spring LDAP typically takes relative DNs:

~~~java
import javax.naming.Name;

import org.springframework.ldap.support.LdapNameBuilder;

Name oldDn = LdapNameBuilder.newInstance("ou=people")
    .add("uid", "alice")
    .build();

Name newDn = LdapNameBuilder.newInstance("ou=contractors")
    .add("uid", "alice")
    .build();
~~~

Use `LdapNameBuilder` to handle DN components containing special characters. Never concatenate strings or call `split(",")`; DN escaping per RFC 4514 differs from LDAP filter escaping per RFC 4515.

### 6.2. Renaming with `LdapTemplate`

~~~java
import javax.naming.Name;

import org.springframework.ldap.core.LdapTemplate;

public final class PersonDnService {

    private final LdapTemplate ldapTemplate;

    public PersonDnService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void moveAlice(Name oldDn, Name newDn) {
        // Both DNs are interpreted relative to the ContextSource base.
        // Target parent must exist and server must permit ModifyDN.
        ldapTemplate.rename(oldDn, newDn);
    }
}
~~~

`LdapTemplate.rename(...)` executes an entry rename via Spring LDAP/JNDI. When moving across parents, verify that your Spring LDAP version, JNDI provider, and LDAP server support ModifyDN with `newSuperior`. This example assumes both DNs belong to the same naming context accessed by `ContextSource`.

**Before calling rename**, check:

1. The old DN exists and falls within allowed business scope.
2. The new parent exists, shares the naming context, and grants ModifyDN rights.
3. The new DN does not collide with another entry.
4. Attributes forming the new RDN conform to schema.
5. Potentially affected DN references have been inventoried.
6. Concurrent jobs/consumers updating the same entry are coordinated to avoid races.

### 6.3. Changing RDN and `deleteOldRDN`

High-level rename APIs may not expose every detail of a ModifyDN request. When business rules require exact control over retaining the old RDN value, use the Spring LDAP/JNDI API appropriate for your version and inspect the `deleteOldRDN` parameter.

Example UID change:

~~~text
Old DN: uid=alice,ou=people,dc=example,dc=org
New DN: uid=alice.nguyen,ou=people,dc=example,dc=org
~~~

If the old RDN is deleted, `uid=alice` is removed from the `uid` attribute; if retained, both values may remain if the schema permits multi-valued `uid`. Do not treat multiple `uid` values as aliases unless the schema and all consumers are designed for it.

### 6.4. Moving an Entire Subtree

Moving an OU containing child entries changes the DNs of all descendants along the new path. Before proceeding:

- Count child entries and locate all DN references pointing to them.
- Verify the server supports renaming/moving non-leaf entries.
- Check ACLs on both the source subtree and destination parent.
- Evaluate timeouts, replication lag, and impact on consuming apps.
- Plan DN mapping updates for every descendant, not just the root OU.

Never test subtree moves directly in production without first verifying server behavior and reference impact.

## 7. Inventorying References Before Changing a DN

### 7.1. Building a Reference Inventory

| Reference Location | How to Locate | Questions to Answer |
| --- | --- | --- |
| Group `member` | Search groups by old DN | How many groups directly contain the entry? |
| Group `uniqueMember` | Search using matching NameAndOptionalUID | Is there an optional UID component to preserve? |
| `manager`, `owner`, `seeAlso` | Search relevant objectClasses/attributes | Is the attribute single-valued or multi-valued? |
| Nested groups | Search groups holding the renamed group's DN | Are there multi-level hierarchies? |
| Custom schema | Inspect schema and application docs | Which attributes store DNs or DN strings? |
| Internal database | Locate `current_dn`/reference columns | Are there foreign keys or indexes relying on DN? |
| Caches/sessions/tokens | Inspect cache keys, claims, and payloads | Do stale DNs need invalidation/expiration? |
| Integrated systems | Inspect mappings/exports/events | Which consumers persist old DNs? |

Not every DN-looking string uses DN syntax; some apps store DNs in custom text attributes. Conversely, some DN-valued attributes are maintained automatically by server referential integrity. Understand each case before updating.

### 7.2. Reading References via LDAP Search

Example searching groups whose `member` equals the old DN. Use `LdapQueryBuilder` to encode assertion values safely:

~~~java
import java.util.List;

import javax.naming.Name;

import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

public List<Name> findGroupsReferencingMember(
        LdapTemplate ldapTemplate,
        String oldFullDn) {

    LdapQuery q = query()
        .base("ou=groups")
        .searchScope(SearchScope.SUBTREE)
        .where("objectClass").is("groupOfNames")
        .and("member").is(oldFullDn);

    return ldapTemplate.search(
        q,
        (ContextMapper<Name>) context ->
            ((DirContextOperations) context).getDn()
    );
}
~~~

This assumes `ContextSource.base=dc=example,dc=org`, group entries reside under `ou=groups`, and the server uses `groupOfNames/member`. `getDn()` returns the group's DN in mapper context for subsequent Spring LDAP operations.

For `groupOfUniqueNames`, query `uniqueMember` and handle **NameAndOptionalUID** syntax properly. Do not apply the plain `member` example blindly to every group type.

**Never concatenate** `oldFullDn` into a raw filter string. DNs containing `*`, `(`, `)`, or backslashes must be encoded under filter escaping rules. DN escaping and filter assertion escaping operate at two separate layers.

### 7.3. References May Live Outside the Searched Branch

Searching only `ou=groups` misses references in `ou=applications`, `ou=services`, other naming contexts, or other directory servers. Scope your search across:

- All naming contexts managed by the application.
- Schema and custom attributes.
- Referrals/partitions/topology.
- Service account read permissions.
- External systems outside LDAP.

An empty search may reflect ACLs or scope limits rather than proving zero references exist.

## 8. Updating References When the Server Does Not Maintain Them

### 8.1. Decide Responsibility Up Front

There are two strategies:

**Strategy A — The directory server maintains references.** If the server has a verified referential integrity overlay or linked attributes that auto-update, let the server handle them. After renaming, re-read key references to confirm. Never run a second manual replacement pass on attributes the server already updated.

**Strategy B — The application maintains references.** If the server does not auto-update an attribute, the application must locate entries containing the old DN and swap in the new DN via a controlled workflow.

Do not mix both strategies casually. If the server updates `member` itself while the app also tries deleting the old value and adding the new one, you hit "old value missing" or duplicate-value errors.

### 8.2. Example Replacing One `member` Value in a Group Entry

The snippet below applies only to `member` attributes with plain DN syntax. Once you have confirmed the server does not maintain the link automatically, update each group entry:

~~~java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

import org.springframework.ldap.core.LdapTemplate;

public void replaceMemberReference(
        LdapTemplate ldapTemplate,
        Name groupDn,
        String oldFullDn,
        String newFullDn) {

    ModificationItem[] changes = {
        new ModificationItem(
            DirContext.REMOVE_ATTRIBUTE,
            new BasicAttribute("member", oldFullDn)
        ),
        new ModificationItem(
            DirContext.ADD_ATTRIBUTE,
            new BasicAttribute("member", newFullDn)
        )
    };

    // Both changes are sent in a single LDAP Modify for the same group entry.
    ldapTemplate.modifyAttributes(groupDn, changes);
}
~~~

Key points:

- `groupDn` is the DN of the **group entry**, not Alice's DN; pass relative/full form matching `ContextSource`.
- `oldFullDn` and `newFullDn` are the **full DN** values stored inside `member`.
- Both ModificationItems execute in one Modify request on **a single entry**; this is not an atomic transaction spanning all group entries.
- If the old value was already updated by the server or modified concurrently, removing it fails. Re-read and reconcile.
- If the group uses `groupOfNames`, schema requires `member`; removing the last member violates schema.
- Modify permissions are required on the group entry and attribute.
- Do not use this verbatim on `uniqueMember` with NameAndOptionalUID unless preserving the optional UID component.

### 8.3. Updating Multiple Groups Is a Multi-Step Workflow

One person may belong to many groups. Each group is a separate LDAP entry, so replacing references across groups yields multiple Modify operations:

~~~text
1. Rename Alice
2. Update cn=reviewers: member old DN -> new DN
3. Update cn=developers: member old DN -> new DN
4. Update cn=on-call: member old DN -> new DN
5. Verify all references
~~~

If step 4 fails, earlier steps have already committed. LDAP provides no default multi-entry ACID transaction, and Spring `@Transactional` does not turn that sequence into an atomic LDAP transaction.

Design a resumable or compensating workflow:

- Persist operation ID plus old and new DNs.
- Persist the discovered reference list.
- Track per-step state: pending, applied, verified, failed.
- Conditionally retry individual references after re-reading current state.
- Run reconciliation to detect any remaining stale values.
- Close the workflow only after every required reference is verified.

### 8.4. Race Conditions Under Concurrent Updates

While a rename is underway, another service may add Alice to a new group using her old DN. If the inventory was captured before the rename, that new reference will be missed.

Ways to reduce risk:

1. Use a maintenance window or business lock on the object being renamed.
2. Pause or serialize group-membership updates where feasible.
3. Capture the reference inventory before renaming.
4. Execute the rename and update references per your chosen server/application strategy.
5. Re-search for the old DN across every inventoried attribute.
6. Repeat reconciliation until no stale references remain in scope.
7. Release the lock and resume normal membership updates.

No single call to `LdapTemplate.rename` guarantees cross-entry, cross-system consistency on its own.

## 9. End-to-End Safe Rename Workflow

~~~mermaid
flowchart TD
    A["Receive DN change request"] --> B["Verify stable ID, old DN, new DN"]
    B --> C["Check parent, schema, permissions, collisions"]
    C --> D["Inventory references and server referential integrity"]
    D --> E["Coordinate / lock related changes"]
    E --> F["Execute ModifyDN"]
    F --> G{"Does server auto-update references?"}
    G -->|Yes| H["Re-read and verify links"]
    G -->|No| I["Replace old DN with new DN per reference"]
    I --> H
    H --> J["Update DB, caches, and integrated systems"]
    J --> K{"Stale references or failed steps left?"}
    K -->|Yes| L["Conditional retry / reconciliation"]
    L --> H
    K -->|No| M["Record audit log and finish"]
~~~

### 9.1. Preflight

Before sending ModifyDN:

- Read the entry at the old DN with the operational account.
- Read stable identifiers such as `entryUUID` or `objectGUID` if supported.
- Confirm the new DN does not exist yet.
- Confirm the new parent and naming context.
- Check `objectClass`, MUST attributes, and new RDN values.
- Determine whether the server runs `slapo-refint`, linked attributes, or equivalent.
- Find DN references in groups, managers, owners, and custom attributes.
- Identify external systems storing the DN.

### 9.2. Execution and Verification

After renaming:

1. Look up the new DN and verify the stable ID still matches the original object.
2. Look up the old DN to confirm no entry remains there, unless an alias or separate valid entry exists.
3. Re-read discovered groups and referencing attributes.
4. Re-search for the old DN across all managed naming contexts and attributes.
5. Inspect descendants if moving a subtree.
6. Update internal replicas, caches, and DN mappings.
7. Write an audit record with operation ID, stable ID, old/new DNs, requester, and per-step outcomes.

### 9.3. If Part of the Workflow Fails

Never immediately reverse-rename when a group update fails. Reverse-renaming is another ModifyDN that can collide or leave even more dangling references.

Instead:

- Leave the operation in a **partial** state.
- Re-read actual directory state.
- Determine which references the server updated itself.
- Continue replacing only references still pointing to the old DN.
- If rollback is mandatory, build a compensation plan from observed state rather than assuming "the last step didn't apply".
- Alert operations if relationships cannot be brought into a consistent state.

## 10. Impact on Spring Data LDAP Repositories and Application Caches

### 10.1. Old Repository IDs Do Not Update Automatically

With an entity:

~~~java
@Id
private Name dn;
~~~

The DN is the ID the repository uses to locate the entry. After a rename, previously loaded Java objects do not automatically learn the new DN. Thus:

~~~java
repository.findById(oldDn); // May no longer be found
repository.findById(newDn); // Finds the entry after rename
~~~

If an application service retains the old object in memory, update its ID or re-read the entity by its new DN. Avoid calling `save(oldEntity)` after a rename without verifying object behavior and DN state.

### 10.2. Caches and External Data Stores

The following places often hold stale DNs:

- Cache keys or cached values.
- SQL records with an `ldap_dn` column.
- Search indexes.
- Pending message queues/outboxes.
- JWT claims or session attributes.
- Integration configs and audit references.
- Other LDAP-consuming applications.

A DN-keyed cache can make one person appear as two objects after a rename. If you key caches by stable ID, you only update the current-DN attribute; without a stable ID, implement explicit alias mappings or cache invalidation.

Avoid embedding mutable DNs in long-lived tokens if the application needs to resolve identity across renames. Place stable identifiers in claims where security and IAM policies permit, and resolve the current DN from an authoritative source.

### 10.3. References in Internal Databases

If an application table uses the DN as a logical foreign key, run an internal migration/transaction to update related rows. However, DB and LDAP updates span two separate systems; never assume an SQL transaction wraps LDAP.

An outbox/workflow pattern can record the rename request, update LDAP, then sync internal records and mark completion. On mid-flight failure, a reconciliation job resumes using the operation ID and observed directory state.

## 11. Diagnosing Why Groups Stop Recognizing a User After Rename

### 11.1. Common Symptoms

| Symptom | Likely Cause | How to Verify |
| --- | --- | --- |
| Alice found by new DN but missing from `reviewers` | `member`/`uniqueMember` still holds old DN | Read group entry and inspect reference values |
| `memberOf` disappears after move | Backlink/server behavior or replication | Check forward links, schema, and server specifics |
| Search by old DN still returns entry | Rename never ran, alias, or lagging replica | Check same endpoint and stable ID |
| Group A updated, Group B did not | Partial multi-entry workflow or differing ACLs | Read each group, inspect operation state |
| Repository sees two records | Local cache/DB keyed by DN | Compare stable IDs and current DN |
| Rename succeeded but group query empty | Server lacks referential integrity for that attribute | Check overlay/linked attribute and raw values |
| Only one application breaks | App persists DN in its own cache/token/DB | Inspect mappings and cache TTL |
| Nested group stops granting access | Reference to group or user DN not updated | Traverse group hierarchy and verify policy |
| Deleting last member rejected | Schema requires `member`/`uniqueMember` | Check MUST attributes and schema errors |
| Some replicas show new DN, others show old | Replication lag | Compare nodes, timestamps, and stable IDs |

### 11.2. Debugging Procedure

1. Use the exact same endpoint, bind identity, and naming context to look up the new DN.
2. Check the stable ID to confirm it is the same underlying entry.
3. Read the raw group entry requesting `member` or `uniqueMember`.
4. Check DN-valued attributes such as `manager`, `owner`, `seeAlso`.
5. Verify whether the server has a matching referential integrity overlay or linked attribute.
6. Search for the old DN across permitted branches and relevant naming contexts.
7. Inspect caches, databases, tokens, and integrated systems.
8. Check replication and ACLs before concluding references are lost.

Example manual check of a group:

~~~bash
ldapsearch -LLL -x \\
  -H ldaps://ldap.example.org:636 \\
  -D "uid=app-reader,ou=service-accounts,dc=example,dc=org" -W \\
  -b "cn=reviewers,ou=groups,dc=example,dc=org" -s base \\
  "(objectClass=*)" dn cn member uniqueMember
~~~

Never put passwords directly on the command line. Output containing DNs/user relationships can be sensitive; store only in authorized operational environments. If an attribute does not appear, check permissions and requested attribute lists before concluding it does not exist.

## 12. Testing Renames and References in an LDAP Test Directory

Mocking `LdapTemplate.rename(...)` only proves the service invoked the method; it never tests server DN updates, schema, or referential integrity. Write integration tests against the actual target directory type or a container configured close to production.

### 12.1. LDIF Fixture

A minimal fixture:

~~~ldif
dn: ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people

dn: ou=contractors,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: contractors

dn: ou=groups,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: groups

dn: uid=alice,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: alice
cn: Alice Nguyen
sn: Nguyen

dn: cn=reviewers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfUniqueNames
cn: reviewers
uniqueMember: uid=alice,ou=people,dc=example,dc=org
~~~

This fixture assumes root `dc=example,dc=org` already exists or is created beforehand. `groupOfUniqueNames` requires `uniqueMember`; if using a different schema, adjust entries to match your server.

### 12.2. Integration Test for Rename

~~~java
import javax.naming.Name;
import javax.naming.ldap.LdapName;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.ldap.core.LdapTemplate;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
class PersonRenameIntegrationTest {

    @Autowired
    LdapTemplate ldapTemplate;

    @Test
    void renameMovesEntryToNewDn() throws Exception {
        Name oldDn = new LdapName("uid=alice,ou=people");
        Name newDn = new LdapName("uid=alice,ou=contractors");

        ldapTemplate.rename(oldDn, newDn);

        var alice = ldapTemplate.lookup(
            newDn,
            new String[] {"uid", "cn"},
            attrs -> new String[] {
                String.valueOf(attrs.get("uid").get()),
                String.valueOf(attrs.get("cn").get())
            }
        );

        assertThat(alice[0]).isEqualTo("alice");
        assertThat(alice[1]).isEqualTo("Alice Nguyen");
    }
}
~~~

This test only proves **the entry moved**. It does not yet prove `uniqueMember` updated. Add assertions reading the group entry after rename. For the old DN, assert the specific exception raised by your Spring LDAP version (such as entry-not-found) rather than catching generic `Exception.class` in the final test suite.

### 12.3. Testing Server Referential Integrity

With the fixture containing group `reviewers`, execute:

1. Read `uniqueMember` before rename.
2. Rename Alice.
3. Re-read the group entry.
4. Check whether the server updated `uniqueMember` to the new DN.
5. If not auto-updated by the server, verify the application workflow replaces the reference.
6. Confirm the old DN no longer appears in managed group entries.
7. Confirm the group still satisfies schema, especially minimum-one-member rules.

Separate tests across two setups:

- **Server with referential integrity:** verify the overlay/linked attribute actually updates automatically.
- **Server without referential integrity:** verify the application workflow detects and replaces stale references.

Never use a different-vendor embedded LDAP server to draw conclusions about production Active Directory or OpenLDAP overlay behavior.

### 12.4. Testing Partial Failures and Retries

~~~text
1. Rename Alice: SUCCESS
2. Update reviewers: SUCCESS
3. Update developers: FAILURE
4. Restart workflow
5. Read current DN + stable ID
6. Detect developers still references old DN
7. Replace only the stale reference
8. Verify all managed references
~~~

Expected outcomes:

- No second Alice entry is created.
- An entry already at the new DN is not renamed again.
- No duplicate members are added.
- The workflow resumes cleanly from observed state.
- Completion is not marked while stale references remain.
- ACL/network errors are classified properly rather than treated as "no references".

## 13. Security and Operations

- Grant service accounts ModifyDN rights only on authorized OUs; this privilege is more sensitive than read/search.
- Grant Modify rights only on the group attributes required for reference maintenance, never directory-wide write access.
- Use LDAPS/StartTLS with CA and hostname verification; never downgrade TLS to attempt a rename.
- Filters containing old DNs must use encoders/builders; DN escaping and filter assertion escaping follow separate rules.
- Restrict who may request DN changes; never let callers submit arbitrary old/new DNs for execution.
- Audit operation IDs, stable IDs, old/new DNs, and step statuses; avoid logging unnecessary sensitive data.
- Alert on partial renames, dangling references, and overdue workflows.
- When group membership drives authorization, never retain stale grants during LDAP outages; enforce defined cache TTLs and fail-safe policies.
- Under replication, verify outcomes on appropriate nodes and account for lag before declaring a rename globally consistent.

## 14. Self-Check Questions

1. How do DN and RDN differ? Why can a DN change while referring to the same object?
2. What are the core inputs of LDAP ModifyDN? What roles do `newSuperior` and `deleteOldRDN` play?
3. Why might a group still store an old DN after a user moves to a different OU?
4. How does `member` differ from `uniqueMember`? Why does `uniqueMember` require attention to NameAndOptionalUID?
5. Is `memberOf` a standard attribute guaranteed to exist on every LDAP server?
6. What problem does OpenLDAP `slapo-refint` solve, and why must you verify the overlay is enabled?
7. Do Active Directory linked attributes guarantee every DN-containing attribute auto-updates?
8. Why should a DN not be used as the stable primary key in a local replica if renames can occur?
9. When a repository entity was loaded prior to a rename, what happens to its `@Id Name dn` field?
10. When should the directory maintain references itself, and when must the application update them manually?
11. Why can all group references not be updated inside a single default LDAP transaction?
12. If a rename succeeds yet one group update fails, how should the workflow recover?
13. Why must you look for references inside nested groups and custom DN-valued attributes?
14. Why must `LdapNameBuilder` construct DNs while `LdapQueryBuilder` searches for DNs in filters?
15. Does a full scan finding zero occurrences of the old DN prove no references remain? Which ACL/scope limits apply?
16. Design an integration test distinguishing a server auto-updating `member` from an application updating it manually.
17. If a parent OU moves, how do descendant DNs and references to them change?
18. When using `objectGUID` or `entryUUID`, which fields must the application update after a rename?
19. Why should you not roll back by immediately reverse-renaming when one reference update step fails?
20. If an authorization cache still holds old group memberships after a rename, what invalidation policy is required?

## 15. Summary

**Changing a DN renames or moves an entry; it does not automatically update every link across the directory and applications.** LDAP ModifyDN updates the renamed/moved entry itself; references such as `member`, `uniqueMember`, `manager`, `owner`, or custom attributes stay synchronized only if the server has a matching mechanism configured. OpenLDAP's referential integrity overlay, Active Directory linked attributes, and other directories behave differently and cannot be generalized across vendors.

In Spring Data LDAP, `@Id Name` and `findById` bind to the current DN. After a rename, re-read by the new DN, update replicas/caches, and verify all references. Use `LdapTemplate.rename` for ModifyDN operations, `LdapQueryBuilder` to find references, and `modifyAttributes` to replace DN-valued attributes when the application owns reference maintenance.

A safe workflow combines **stable identifiers, reference inventories, server capability checks, coordinated updates, idempotency, reconciliation, and auditing**. When a multi-entry or cross-system operation fails midway, resume and reconcile from observed state rather than assuming global transactions.

### References

- [RFC 4511 — LDAPv3 Protocol: ModifyDN Operation](https://www.rfc-editor.org/rfc/rfc4511).
- [RFC 4512 — LDAP Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512).
- [RFC 4514 — String Representation of Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514).
- [RFC 4515 — LDAP String Representation of Search Filters](https://www.rfc-editor.org/rfc/rfc4515).
- [RFC 4519 — LDAP Schema for User Applications: groupOfNames and groupOfUniqueNames](https://www.rfc-editor.org/rfc/rfc4519).
- [RFC 4530 — entryUUID LDAP Operational Attribute](https://www.rfc-editor.org/rfc/rfc4530).
- [OpenLDAP Administrator's Guide — Referential Integrity Overlay](https://www.openldap.org/doc/admin26/guide.html).
- [Microsoft Learn — Linked Attributes](https://learn.microsoft.com/en-us/windows/win32/ad/linked-attributes).
- [Microsoft Learn — Choosing an Active Directory Attribute Syntax](https://learn.microsoft.com/en-us/windows/win32/ad/choosing-a-syntax).
- [Spring LDAP Reference — Basic Usage and LdapTemplate](https://docs.spring.io/spring-ldap/reference/basic-usage.html).
- [Spring LDAP API — LdapOperations (rename and update)](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapOperations.html).
- [Spring LDAP Reference — Object-Directory Mapping](https://docs.spring.io/spring-ldap/reference/odm.html).
