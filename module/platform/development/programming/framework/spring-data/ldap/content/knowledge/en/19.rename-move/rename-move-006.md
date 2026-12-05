# DN References in Groups or Other Entries After Renaming

## Learning Objectives

After this lesson, you will be able to:

1. Explain why changing an LDAP entry's **DN (Distinguished Name)** can make **DN references** in groups, manager profiles, or external systems stale.
2. Distinguish **direct references** via `groupOfNames.member`, `groupOfUniqueNames.uniqueMember`, `manager`, `owner`, `seeAlso` from **backlink** relationships like `memberOf`.
3. Understand the limits of **LDAP Modify DN**: renaming an entry does not automatically update every attribute containing a DN on other entries.
4. Identify cases where the server maintains referential integrity automatically versus cases where the application must reconcile them itself.
5. Use Spring LDAP `LdapTemplate` to find groups/entries still referencing the old DN and update `member` values using `ModificationItem` in a controlled manner.
6. Design a rename/move workflow that handles ACLs, collisions, timeouts, retries, and references across external systems.
7. Test renames, moves, nested groups, and access permissions against a real directory instead of only mocking repositories.

This lesson belongs to the **Rename and Move** chapter of the `SPRING_DATA_LDAP` module. In this module, a Java application accesses an LDAP directory service via repositories and maps hierarchical entries to Java objects; operating correctly also requires understanding DNs, `objectClass`, schemas, `LdapTemplate`, CRUD, safe filters, connection security, and testing against a directory.

## 1. The Problem: Entry DN Changed, but References Still Point to Old DN

Suppose a user has DN:

```text
uid=an.nguyen,ou=people,dc=example,dc=org
```

and the group `developers` contains that user:

```ldif
dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: developers
member: uid=an.nguyen,ou=people,dc=example,dc=org
```

After transferring the user to another unit, the new DN is:

```text
uid=an.nguyen,ou=alumni,dc=example,dc=org
```

If the `member` value is **not updated**, the group still holds:

```text
member: uid=an.nguyen,ou=people,dc=example,dc=org
```

At this point the group holds a DN value that used to be valid, yet **no longer points to the user's current address**. Many membership checks querying by the new DN will fail to match the old value.

```mermaid
flowchart LR
    U["User: new DN under ou=alumni"] -->|LDAP Modify DN| N["Entry has been moved"]
    G["Group developers"] -->|"member = old DN"| O["uid=an.nguyen,ou=people"]
    O -.->|"reference no longer matches"| N
    R["Reference sync operation"] -->|"member = new DN"| G
```

**Core point:** A DN is **an entry's locator name in the tree**. A DN change may preserve the directory entity, but **DN-valued references** in other entries still need to be addressed.

Some LDAP servers have automatic reference-updating mechanisms; others lack them, do not have them enabled, or only update a subset of attributes. **Never assume** all LDAP directories automatically fix `member`, `manager`, and non-directory data when a user is renamed.

## 2. Distinguishing Entity Identity, DN, and DN References

An account may carry multiple kinds of "identifying" information:

| Concept | Example | What is it used for? |
| --- | --- | --- |
| **Current DN** | `uid=an.nguyen,ou=alumni,dc=example,dc=org` | Locates the entry in the directory |
| **RDN** | `uid=an.nguyen` | Distinguishes the entry from peers under the same parent |
| **Login ID** | `uid: an.nguyen` | Login/search value; not inherently immutable |
| **Server-managed ID** | `entryUUID` or `objectGUID` when supported | Can help track the same entry across rename/move |
| **DN reference** | `member: uid=an.nguyen,ou=people,...` | Another entry storing the target entry's name |

LDAP DNs are typically represented as strings per **RFC 4514**; DN matching semantics depend on the directory's syntax and matching rules. Do not treat two DN strings with different whitespace or escaping as two different identities simply using `String.equals(...)`.

### 2.1. How Do Rename and Move Alter the DN?

Three scenarios:

```text
# Rename: change RDN, keep OU
Before: uid=an.nguyen,ou=people,dc=example,dc=org
After:  uid=an.tran,ou=people,dc=example,dc=org

# Move: keep RDN, change parent
Before: uid=an.nguyen,ou=people,dc=example,dc=org
After:  uid=an.nguyen,ou=alumni,dc=example,dc=org

# Rename + move
Before: uid=an.nguyen,ou=people,dc=example,dc=org
After:  uid=an.tran,ou=alumni,dc=example,dc=org
```

**All three change the full DN.** If another entry stores the **previous full DN**, the reference can break even if the user still exists and their `cn` and `mail` are unchanged.

### 2.2. What Happens to Child Entries When Moving an OU?

If you move:

```text
ou=engineering,ou=people,dc=example,dc=org
```

to:

```text
ou=engineering,ou=departments,dc=example,dc=org
```

then the full DNs of child entries also change when the server actually moves the subtree. A group storing the DN of a member beneath the old OU may need updating even though **the user's own RDN did not change**.

Verify whether the directory supports subtree moves and whether its referential integrity mechanism covers **child DNs**. Never treat moving a parent as a change affecting only the parent entry.

## 3. Common Attributes Containing DN References

### 3.1. groupOfNames Groups

`groupOfNames` per RFC 4519 has `cn` and `member`; `member` is a multi-valued attribute containing DNs:

```ldif
dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: developers
member: uid=an.nguyen,ou=people,dc=example,dc=org
member: uid=lan.tran,ou=people,dc=example,dc=org
```

When user An moves to `ou=alumni`, evaluate whether the server already updated the old `member` value; if not, update the reference per application policy.

**Do not simply replace the entire `member` attribute with the new DN.** A group may have thousands of members; replacing the entire multi-valued attribute risks dropping other members added concurrently.

### 3.2. groupOfUniqueNames Groups

Another group type:

```ldif
dn: cn=security-review,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfUniqueNames
cn: security-review
uniqueMember: uid=an.nguyen,ou=people,dc=example,dc=org
```

The reference is stored in `uniqueMember`, **not `member`**. The `NameAndOptionalUID` syntax also permits an optional UID suffix; if data includes that component, you cannot always handle it by swapping a plain DN string without understanding the syntax and server rules.

A referential integrity mechanism might track `member` yet not be configured for `uniqueMember`. Inspect the actual schema and the list of attributes watched by the plugin/server.

### 3.3. Other Linking Attributes

Common LDAP attributes with **DN** syntax or containing links to DNs:

| Attribute / data | Relationship typically represented | Risk when target changes DN |
| --- | --- | --- |
| `groupOfNames.member` | Group members | Group lookup/authorization uses old DN |
| `groupOfUniqueNames.uniqueMember` | Group members via uniqueMember | Reference fails to match if value is not updated |
| `manager` | Manager's DN | HR records point to old DN |
| `owner` | Owner/related entry DN per schema | Owner lookup returns wrong/missing result |
| `seeAlso` | Link to another entry | Link carries old DN |
| `roleOccupant` | Role member/occupant | Role membership breaks if not updated |
| LDAP ACL configuration | Rules may specify subject/target DN | Policy may no longer apply properly |
| Internal DB/cache/URLs | Places where apps store DN as a key | Requires mapping updates or invalidation |

**Not every DN-looking attribute shares the same matching rule.** Inspect the actual schema before editing. A custom attribute might store a DN as a plain string; the LDAP server will not automatically recognize it as a reference needing updates.

### 3.4. `memberOf` Is a Backlink, Not Always Source Data

In Active Directory and some LDAP directories with plugins, a user entry may expose:

```text
memberOf: cn=developers,ou=groups,dc=example,dc=org
```

However, `memberOf` is usually a **backlink/operational or computed attribute** derived from server-managed membership links; you should not try to update it by writing directly to `memberOf` on the user.

The direct source of the relationship is usually a **forward link** such as `member` on the group. When the server maintains backlinks, updating the forward link causes `memberOf` to update accordingly. Do not infer from being able to read `memberOf` that every server supports backlinks or reflects every group.

In Active Directory, the **primary group** also has an exception via `primaryGroupID`, which typically does not appear in `memberOf`. Nor should you assume reading `memberOf` automatically expands all nested groups.

## 4. Does Modify DN Automatically Update Other References?

RFC 4511 defines **Modify DN** with the following fields:

```text
entry        = current DN
newrdn       = new RDN
deleteoldrdn = keep or delete old RDN values
newSuperior  = new parent DN (optional)
```

An LDIF example changing both RDN and OU:

```ldif
dn: uid=an.nguyen,ou=people,dc=example,dc=org
changetype: modrdn
newrdn: uid=an.tran
deleteoldrdn: 1
newsuperior: ou=alumni,dc=example,dc=org
```

Modify DN changes **the target entry's name** per server rules. It **does not carry a list of all external references to update**. The `deleteoldrdn` field applies only to the **old RDN value inside the renamed entry itself**, not to automatically deleting/replacing `member` or `manager` values on other entries.

### 4.1. Referential Integrity Is an Optional Directory Capability

Some servers provide **referential integrity** mechanisms:

- **OpenLDAP**: provides the `refint` overlay, configurable to watch DN-valued attributes such as `member` and `manager` depending on deployment.
- **Active Directory**: has internal link mechanisms for several linked-value attributes such as `member`/`memberOf`; update behavior on rename/move can differ from OpenLDAP and also depends on topology, replication, and partitions.
- **Other directories**: may provide custom plugins, rules, or admin services, or **may not maintain links automatically at all**.

Check on **the exact server and version in use**:

1. Is the referential integrity mechanism enabled?
2. **Which attributes** does it track?
3. Does it update on rename, move, delete, and subtree move?
4. Does it handle references across backends or naming contexts?
5. Does it take effect synchronously immediately or asynchronously via a queue?
6. How do replica state and replication lag affect subsequent reads?

**Do not blindly update if the server already fixed it**: an application call trying to add the new DN again may fail with `typeOrValueExists`; trying to remove an old DN already gone may fail with `noSuchAttribute`. To make workflows re-runnable, always check actual state and handle these cases.

## 5. Consequences for Users and Authorization

A system may query groups directly with a filter:

```text
(&(objectClass=groupOfNames)
  (member=uid=an.nguyen,ou=alumni,dc=example,dc=org))
```

If the group still holds the old DN in `ou=people`, the filter does not match.

### 5.1. Why Can Access Permissions Change Even When the Password Is Correct?

```mermaid
flowchart TD
    A["User authenticates with new DN"] --> B["Spring Security queries direct groups"]
    B --> C["Search groups with member=new DN"]
    C --> D{"Group updated reference?"}
    D -->|Yes| E["Return matching groups"]
    D -->|No| F["Expected group not found"]
    E --> G["Map authorities per policy"]
    F --> H["Roles may be missing"]
```

A successful bind only verifies credentials. If groups are queried by `member=<user DN>` while groups have not updated the DN, roles may be missing. Worse, stale cached data or DN reuse can cause **identity misassignment** if the application fails to distinguish stable IDs from locator names.

Never grant fallback default privileges to "compensate" for failing to read groups. For critical authorization paths, enforce a **fail-closed** error policy or an approved privilege-downgrade procedure.

### 5.2. DNs Can Be Reused

After a rename, the old DN may be assigned to another entry if policy permits. An un-updated old `member` value could inadvertently point to the **new entry** created at the old DN.

Thus **stale references do not merely drop group membership**—they can also grant wrong memberships if DNs are reused. Manage uniqueness, auditing, and refint or manual verification commensurate with risk.

### 5.3. References in Nested Groups

Groups can also be members of other groups:

```ldif
dn: cn=all-staff,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: all-staff
member: cn=developers,ou=groups,dc=example,dc=org
```

If **the DN of group `developers` changes**, not only user references but also `member` on the **parent group** may require updating. In nested group structures, inspect reference chains upward into parent groups and guard against cycles when resolving indirect permissions.

## 6. Finding Entries Still Holding the Old DN with LdapTemplate

Suppose `ContextSource` has base DN `dc=example,dc=org`. Full DNs before and after:

```text
oldUserDn = uid=an.nguyen,ou=people,dc=example,dc=org
newUserDn = uid=an.nguyen,ou=alumni,dc=example,dc=org
```

In `groupOfNames`, the search must match `member` containing the **old full DN**. Use `LdapQueryBuilder` to avoid concatenating raw input into LDAP filters.

### 6.1. Querying groupOfNames with member Pointing to Old DN

```java
import java.util.List;
import javax.naming.Name;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

public final class StaleGroupReferenceFinder {

    private final LdapTemplate ldapTemplate;

    public StaleGroupReferenceFinder(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findGroupNamesReferencing(Name oldFullDn) {
        if (oldFullDn == null || oldFullDn.size() == 0) {
            throw new IllegalArgumentException("oldFullDn required");
        }

        LdapQuery q = query()
            .base("ou=groups")
            .searchScope(SearchScope.SUBTREE)
            .attributes("cn")
            .where("objectClass").is("groupOfNames")
            .and("member").is(oldFullDn.toString());

        return ldapTemplate.search(
            q,
            (AttributesMapper<String>) attributes ->
                (String) attributes.get("cn").get()
        );
    }
}
```

With a fixture having only one group `developers` holding the old DN, the expected result contains `developers`.

**Important distinctions:**

- `oldFullDn` is the **user's full DN**, used as the **value of the `member` attribute**.
- `base("ou=groups")` is a **DN relative to ContextSource's base**, specifying where to search for groups.
- `and("member").is(...)` handles LDAP filter escaping.
- `cn` is only a display value; to update a group accurately, resolve the **group's actual DN** via an appropriate mapper or trusted source. Two groups in different OUs can share the same `cn`.

`AttributesMapper` does not necessarily provide the group's DN in the Java result above. For an actual remediation tool, use `ContextMapper`/`DirContextOperations` to obtain the group DN, **verify whether the returned DN is relative or full** per the API and `ContextSource`, and then pass it to `modifyAttributes(...)`.

### 6.2. Do Not Limit Checks to groupOfNames

If the directory also uses `groupOfUniqueNames`, query by `uniqueMember` and its corresponding value syntax. If the application stores `manager` or `seeAlso` under `ou=people`, search by those attributes across managed branches.

Example finding entries whose `manager` points to the old DN:

```java
LdapQuery managersToUpdate = query()
    .base("ou=people")
    .searchScope(SearchScope.SUBTREE)
    .where("manager").is(oldFullDn.toString());
```

This is an **illustrative snippet inside a method having `oldFullDn` and the corresponding `LdapQuery`, `SearchScope`, and `query` imports**. Do not scan the entire DIT if the workflow is only authorized to manage a few branches.

### 6.3. Beware of Empty Results

Finding zero entries with `member=old DN` could mean:

- The server **already updated** the reference automatically.
- The group no longer contains the user.
- The bind account **lacks search permissions** on the group or the `member` attribute.
- The search base/scope does not cover the group.
- The group uses `uniqueMember` or another schema.
- Data on another replica has not synchronized yet.
- The old DN was written in a syntactically equivalent form that the attribute's matching rule did not match as expected.

Hence, an empty result is **not definitive proof** that all references are up to date.

## 7. Updating a Group with Spring LDAP Without Overwriting Other Members

Suppose you located group `cn=developers,ou=groups` and confirmed `member` still holds the old DN. Instead of reading the entire list and calling `REPLACE_ATTRIBUTE`, you can construct a single **LDAP ModifyRequest** with two value modifications:

1. **ADD** the new DN to `member`.
2. **REMOVE** the old DN from `member`.

Spring LDAP provides `LdapTemplate.modifyAttributes(Name, ModificationItem[])`, using JNDI `ModificationItem`.

### 7.1. Java Example Updating an Identified Group

```java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

import org.springframework.ldap.core.LdapTemplate;

public final class GroupMemberReferenceUpdater {

    private final LdapTemplate ldapTemplate;

    public GroupMemberReferenceUpdater(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void replaceOneMemberDn(
            Name groupRelativeDn,
            Name oldUserFullDn,
            Name newUserFullDn) {

        if (groupRelativeDn == null
                || oldUserFullDn == null
                || newUserFullDn == null) {
            throw new IllegalArgumentException("DN must not be null");
        }

        if (oldUserFullDn.equals(newUserFullDn)) {
            return;
        }

        ModificationItem[] changes = {
            new ModificationItem(
                DirContext.ADD_ATTRIBUTE,
                new BasicAttribute(
                    "member", newUserFullDn.toString()
                )
            ),
            new ModificationItem(
                DirContext.REMOVE_ATTRIBUTE,
                new BasicAttribute(
                    "member", oldUserFullDn.toString()
                )
            )
        };

        ldapTemplate.modifyAttributes(groupRelativeDn, changes);
    }
}
```

Illustrative call (inside a method with `Name` and `LdapNameBuilder` imported):

```java
Name groupRelativeDn = LdapNameBuilder
    .newInstance("ou=groups")
    .add("cn", "developers")
    .build();

// oldUserFullDn and newUserFullDn are verified full DNs.
updater.replaceOneMemberDn(
    groupRelativeDn, oldUserFullDn, newUserFullDn
);
```

Here `groupRelativeDn` is relative to `ContextSource.base = dc=example,dc=org`. `oldUserFullDn`/`newUserFullDn` are the DN values stored in `member`. **Never swap these two kinds of DNs.**

### 7.2. Why ADD Before REMOVE?

In standard `groupOfNames` schemas, `member` is a mandatory attribute. If a group has only one member, issuing REMOVE before adding the new DN could create an intermediate state that violates schema constraints. Adding first and then removing expresses the intent **never to empty the member list** during the modification sequence.

LDAP ModifyRequest processes the `ModificationItem` list in order and guarantees atomicity for **one entry** within a single request (`RFC 4511, Modify Operation`). However, do not extend the atomicity of modifying **one group** to renaming the user, modifying ten other groups, and updating external systems.

**The example above is intentionally a low-level helper, not retry-idempotent.** It assumes:

- The new DN is **not yet** in `member`; if already present, ADD may fail with `typeOrValueExists`.
- The old DN is **still** in `member`; if already removed by refint, REMOVE may fail with `noSuchAttribute`.
- The account has permission to modify `member` on the group.
- The group DN is accurate and the group matches the expected schema.
- No other worker is concurrently modifying the same group in violation of concurrency rules.

Check state before the operation and **re-read afterward**; on `typeOrValueExists` or `noSuchAttribute`, reconcile rather than retrying endlessly.

### 7.3. Application-Level Idempotent Workflow

To make an operation safe to re-run:

```text
Read group by DN / stable ID
    |
    +-- Contains old DN? ---- No ---> Check new DN
    |                                    |
    |                                    +-- Yes -> Already updated
    |                                    +-- No  -> Needs state investigation
    |
    +-- Yes
         |
         +-- new DN absent  -> ADD new, REMOVE old in one ModifyRequest
         |
         +-- new DN present -> REMOVE old only per business rules
         |
         +-- Re-read group; verify new is present and old is absent
```

**Concurrency note:** Between reading and modifying, another actor could edit the group. A server may support assertion controls or custom transaction semantics to detect concurrent edits, but never assume Spring LDAP provides an ACID transaction spanning multiple LDAP entries.

Never update `member` with `REPLACE_ATTRIBUTE` using a previously fetched list when another caller might add members in the meantime: that can silently drop concurrent additions.

## 8. Changing User DN via LdapTemplate and Then Updating References

Spring LDAP provides `LdapTemplate.rename(oldDn, newDn)` to execute a DN change. Example with `ContextSource` base `dc=example,dc=org`:

```java
import javax.naming.Name;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public final class PersonMoveExample {

    private final LdapTemplate ldapTemplate;

    public PersonMoveExample(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void moveToAlumni(String loginId) {
        Name oldRelativeDn = LdapNameBuilder
            .newInstance("ou=people")
            .add("uid", loginId)
            .build();

        Name newRelativeDn = LdapNameBuilder
            .newInstance("ou=alumni")
            .add("uid", loginId)
            .build();

        ldapTemplate.rename(oldRelativeDn, newRelativeDn);
    }
}
```

**Important:** The method above **only performs the rename/move**; it **does not prove** that all group/manager references were updated. Afterward, check the server's referential integrity capability and reconcile any missing references.

This snippet assumes a fixed naming convention `uid=<loginId>`; in directories with `cn` RDNs or varying OUs, fetch the user's **actual current DN** first rather than guessing it from input.

### 8.1. Avoid Confusing rename with Certain ODM Update Paths

Spring LDAP ODM uses `@Id Name dn` and optionally `@DnAttribute` to compute DNs. In some ODM update paths where the recomputed DN differs from the initial DN, the framework may perform **unbind + bind (delete/recreate)** rather than Modify DN; verify against the exact API version in use.

This can affect:

- Server-managed identifiers such as `entryUUID` if the entry is recreated.
- DN references and referential integrity plugin behavior.
- Audit/replication events: delete/add differs from modifyDN.
- Operational attributes that are not fully mapped.

If business requirements specify **renaming the same entry and preserving server identity wherever possible**, select the right API and test the real mechanism rather than editing a Java property and calling save/update.

## 9. Synchronization Sequence: Server-Maintained or App-Reconciled?

There are two main models.

### 9.1. Model A: Directory Maintains References

```mermaid
sequenceDiagram
    participant App as Application
    participant LDAP as LDAP server
    participant Ref as Referential integrity
    App->>LDAP: ModifyDN(oldDN, newDN)
    LDAP->>Ref: Process rename / update references
    LDAP-->>App: Operation result
    App->>LDAP: Search member=oldDN and member=newDN
    LDAP-->>App: Actual reference state
    App->>App: Reconcile ACLs/caches/external systems
```

The application does not blindly send `modifyAttributes`. It re-reads to verify which attributes the server updated; if updates are eventual/asynchronous, define wait times and observation checks.

**Never assume a rename callback returning success means every backend, replica, or group updated simultaneously.**

### 9.2. Model B: Application Is Responsible for Reconciling

```mermaid
flowchart TD
    A["DN change request"] --> B["Authorize and verify current DN"]
    B --> C["Identify references in managed scope"]
    C --> D["Record audit / recovery plan"]
    D --> E["LDAP ModifyDN"]
    E --> F{"DN change succeeded?"}
    F -->|No or timeout| G["Reconcile old/new DN; no blind retry"]
    F -->|Yes| H["Find groups/entries still using old DN"]
    H --> I["Update each reference per ACL and schema"]
    I --> J["Re-read new/old references"]
    J --> K["Update DB/caches; verify authorization"]
    K --> L["Complete or record partial failure"]
```

Because no global transaction spans **user entry + all groups + external non-LDAP databases**, a rename can succeed while updating one of the groups fails.

A production design typically requires:

- **Operation ID** for auditing and preventing two competing rename workflows.
- **Compensation/reconciliation job table** or reliable queue when updating many references.
- **Idempotent retries** with backoff, limits, and post-timeout state checks.
- **Classified exception handling**; never swallow errors and report "rename complete" while stale references still affect permissions.
- **Partial success reporting** if the workflow cannot finish in one step.

### 9.3. Specifically for Timeouts

If the client hits a timeout after `ldapTemplate.rename(...)`, **the server may have changed the DN while the response failed to reach the client**. Do not immediately execute an identical rename or run a "rollback" assuming the rename never happened.

Before acting:

1. Look up both the old DN and new DN.
2. Compare server-managed stable IDs if available (`entryUUID`/`objectGUID` depending on server).
3. Inspect operation/audit logs where permitted.
4. Check reference state on groups.
5. Decide how to resume/reconcile based on verified data.

If the target DN already exists, distinguish whether it is **the same entry that was just renamed** or another entry occupying that name; do not simply see `NameAlreadyBoundException` and conclude the operation succeeded.

## 10. Permissions and Connections Needed to Update References

A rename workflow requires at least two sets of permissions:

- **ModifyDN permissions** on the entry and old/new parents per server policy.
- **Attribute modification permissions** on referencing groups/entries, e.g., modifying `member` under `ou=groups`.

An account permitted to rename users **does not automatically have permission to update group memberships**. Conversely, a group-management account may be allowed to edit `member` but forbidden from moving users.

| Step | Affected DN/attribute | Permissions to verify |
| --- | --- | --- |
| Find user | `uid`/`cn` under `ou=people` | Search/read |
| Change DN | Entry and old/new parents | Specific rename/move permissions |
| Find groups with old reference | `member` under `ou=groups` | Search/filter on `member` |
| Replace member DN | `groupOfNames.member` | Group modify permission |
| Update manager | `manager` on staff entries | Modify permission on `manager` attribute |
| Reconcile | Read new DN and references | Search/read across both old/new scopes |

Never fix missing permissions by granting **directory-wide write access** to a routine query account. Separate accounts/services by function and follow an approved administrative workflow.

Connections should use **LDAPS or StartTLS** with certificate verification; never place bind passwords in source code, logs, or traces. When building filters to search for the old DN, use query builders rather than raw string interpolation.

## 11. Where References Are Stored Outside LDAP

Even when the server maintains `member` and `manager` automatically, the following places **are not automatically updated by the LDAP server** without dedicated integration:

| System | Typically stored data | Consequence |
| --- | --- | --- |
| Java application | `person.getDn()` in loaded objects | Objects still hold old DN |
| Cache | Key is full DN | Cache misses or stale lookups |
| Database | `directory_dn` linking profiles | Relationships point to wrong entry |
| Search index | DN inside documents | Searches by old DN return stale results |
| Token/session | DN in claims/principal | Authorization may rely on stale data |
| Events/outbox | Payloads with before/after DNs | Consumers must reconcile and handle out-of-order events |
| External workflows | Approvers/managers stored by DN | Tasks, approvals, or notifications break |

If you must track **the same person** across renames/moves, consider a **persistent identity key** genuinely guaranteed by the directory. The DN remains the **current address**; do not use it as an immutable key across all systems.

Example data model:

```text
sourceIdentityKey = "directory-provided stable ID"
currentDn         = "uid=an.nguyen,ou=alumni,dc=example,dc=org"
loginId           = "an.nguyen"
lastReconciledAt  = "..."
```

Do not assume `uid`, `entryUUID`, or `objectGUID` carry identical semantics across every directory. Test behavior across delete/recreate, backup/restore, server migration, or multi-source synchronization.

### 11.1. Beware of Permission Caches

If group memberships are cached by DN, two bugs can occur after a rename:

- Tokens/caches holding the old DN cause `member` lookups using the new DN to miss valid permissions.
- An old DN reused for another entry causes the cache to misidentify users unless keys are properly distinguished.

Define TTLs, invalidation, stable IDs, auth sessions, and rename events. For sensitive privileges, consider forcing an authority refresh after an account name changes.

## 12. Common Pitfalls

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| User rename succeeds, yet roles disappear | Group `member` still holds old DN | Search by `member=oldDN`; reconcile with `member=newDN` |
| `memberOf` on user has not updated | Backlink maintained asynchronously by server, or plugin missing | Check forward `member`, server/refint/replication |
| Attempting to edit `memberOf` fails | Read-only/computed attribute | Update the forward link per directory mechanics |
| `modifyAttributes` reports `typeOrValueExists` | New DN already present in group | Re-read; if old DN is gone, update may already be complete |
| `modifyAttributes` reports `noSuchAttribute` | Old DN already deleted by refint or another worker | Reconcile; do not retry blindly |
| Entire group ends up with only one member | Code used `REPLACE_ATTRIBUTE` overwriting the list | Edit individual values; check concurrency |
| `groupOfNames` rejects removing last member | `member` is a mandatory attribute | When replacing a member, add the new one before removing the old one |
| Looking up manager by old DN returns nothing | `manager` not updated | Search entries with `manager=oldDN` and update within permissions |
| Nested group loses permissions | Child group DN changed, but parent group not updated | Audit membership references of parent groups |
| Stale-reference search returns empty | ACL blocks search, narrow base, different schema, or replica lag | Check bind identity, scope, attributes, and replicas |
| `uniqueMember` group not found with `member` filter | Wrong schema/attribute | Use `uniqueMember` and handle optionalUID properly |
| User rename breaks cache/database | Stored DN as an immutable ID | Use a stable identity key, invalidation, and reconciliation |
| Moving parent OU makes many users disappear | Child DNs also changed across the subtree | Rescan references for the entire subtree |
| Timeout after ModifyDN retried and caused error | Unknown whether server finished | Check old/new DNs and stable ID before retrying |

## 13. Integration Testing Against a Real Directory

Service unit tests can mock `LdapTemplate.rename(...)` and `modifyAttributes(...)` to verify call ordering, but **cannot prove** a real server has refint enabled, permits ModifyDN, or updates `member` per schema.

Use a dedicated test directory and avoid running rename/move tests in production. Fixture:

```ldif
dn: dc=example,dc=org
objectClass: top
objectClass: domain
dc: example

dn: ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people

dn: ou=alumni,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: alumni

dn: ou=groups,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: groups

dn: uid=an.nguyen,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an.nguyen
cn: An Nguyen
sn: Nguyen

dn: uid=lan.tran,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan.tran
cn: Lan Tran
sn: Tran

dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: developers
member: uid=an.nguyen,ou=people,dc=example,dc=org
member: uid=lan.tran,ou=people,dc=example,dc=org
```

This seed includes **two members** to verify that updating An's DN **does not drop Lan**. Configure bind accounts, LDAP permissions, TLS, and schemas accordingly on the test server.

### 13.1. Key Verification Steps

1. **Before rename:** Searching group `developers` by `member=oldDN` returns exactly one group.
2. **Rename/move:** Execute ModifyDN from `ou=people` to `ou=alumni` with appropriate permissions.
3. **Locate:** Verify no entry remains at old DN, new DN exists, and stable ID stayed unchanged if supported/guaranteed by server.
4. **Check refint:** Search `member=oldDN` and `member=newDN` to observe whether the server updated the reference automatically.
5. **Reconcile if needed:** Update the group still holding old DN via ModifyRequest.
6. **Preserve other members:** Confirm Lan's `member` entry remains intact.
7. **Authorization:** Querying An's direct groups by new DN yields the policy-expected result.
8. **Negative tests:** Test read-only account, non-existent group, already-existing new DN, schema-invalid attribute, and timeout.
9. **Idempotency:** Re-running reconciliation neither deletes the new DN nor enters an infinite error loop.
10. **Cleanup:** Clean up test entries, restore initial state, or rebuild the test directory.

### 13.2. Expected Outcome Matrix

| Scenario | Outcome to verify |
| --- | --- |
| Directory enables refint for `member` | Server updates member; app reconciles without adding duplicates |
| Directory disables refint | App detects oldDN and updates to newDN per rules |
| Rename child group | Parent group has `member` pointing to new group DN or gets reconciled |
| `manager=oldDN` | Updated within application scope and permissions |
| Group with only one member | Member replacement does not violate group schema |
| Group with multiple members | Only target DN changes; other members remain intact |
| NewDN already present before retry | No duplicate ADD; re-read state |
| OldDN missing | Do not blindly REMOVE or declare failure |
| Bind account lacks group modify permission | Rename may succeed, but reconcile must report error |
| Referral/replica lag | Never treat missing search results as proof all references are updated |
| Move entire subtree | Verify child DNs and all related references |
| Untrusted LDAPS certificate | Client rejects connection; never bypass TLS |

### 13.3. Inspecting with ldapsearch

Before or after renaming, find groups containing the old DN with a test client:

```bash
ldapsearch -LLL -x \
  -H "ldaps://ldap.example.org:636" \
  -D "uid=ldap-reader,ou=service,dc=example,dc=org" -W \
  -b "ou=groups,dc=example,dc=org" \
  "(member=uid=an.nguyen,ou=people,dc=example,dc=org)" \
  dn cn member
```

And search for the new reference:

```bash
ldapsearch -LLL -x \
  -H "ldaps://ldap.example.org:636" \
  -D "uid=ldap-reader,ou=service,dc=example,dc=org" -W \
  -b "ou=groups,dc=example,dc=org" \
  "(member=uid=an.nguyen,ou=alumni,dc=example,dc=org)" \
  dn cn member
```

`-W` prompts interactively for the password. These are dummy DNs, endpoints, and data. For DNs containing special characters, apply proper **LDAP filter** escaping; production code should use `LdapQueryBuilder` instead of shell/raw filter string interpolation.

Search results can be affected by ACLs: use the application's actual bind identity and verify which attributes are truly readable.

## 14. Practice Exercise

Suppose `ContextSource` has base `dc=example,dc=org`, and the initial user is:

```text
uid=mai,ou=people,dc=example,dc=org
```

After moving:

```text
uid=mai,ou=alumni,dc=example,dc=org
```

There are two related entries:

```ldif
dn: cn=team-a,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: team-a
member: uid=mai,ou=people,dc=example,dc=org

dn: uid=linh,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: linh
cn: Linh Tran
sn: Tran
manager: uid=mai,ou=people,dc=example,dc=org
```

**Question A.** Which attributes on which entries currently contain Mai's old DN?

**Question B.** LDAP ModifyDN succeeded. Can you conclude `team-a` and Linh's `manager` were updated automatically?

**Question C.** If the directory does not enable referential integrity, which attributes must be searched to find stale references?

**Question D.** When updating `team-a`, why should you avoid using `REPLACE_ATTRIBUTE member` with a previously captured list?

**Question E.** A reconciliation run reports `typeOrValueExists` because the new DN is already in `member`. Should you loop and retry ADD endlessly?

**Question F.** Why can changing a user's DN affect Spring Security group lookups even when the user binds with the right password?

**Question G.** If another user's parent OU is moved, what impact can child entry DNs experience?

### Suggested Answers

- **A:** `team-a.member` and `uid=linh,... .manager` store Mai's old full DN.
- **B:** No. It depends on the server/overlay/plugin, tracked attribute list, and replication. You must verify.
- **C:** `member` on groups, `manager` on staff profiles, and other DN-valued attributes within the application's managed scope.
- **D:** It can overwrite values added concurrently by someone else; update individual values with concurrency checks and re-read.
- **E:** No. Re-read the group, verify whether `newDN` is present and `oldDN` has been removed; perform only the missing step.
- **F:** Many authorization checks search for `member=<current DN>`; a group still holding the old DN causes the filter not to match.
- **G:** Child entries' full DNs also change when the server executes a subtree move; references to child DNs must be reviewed.

## 15. Core Takeaways

**Changing a DN is not merely renaming one entry.** Whenever a DN appears in `groupOfNames.member`, `groupOfUniqueNames.uniqueMember`, `manager`, `owner`, or external systems, a rename/move can directly affect memberships, authorization, and identity.

- **LDAP ModifyDN** renames the target entry; updating references in other entries depends on **server referential integrity** or application workflows.
- **`memberOf` is typically a backlink**; never try to write it directly in place of the forward link `member`.
- **Find stale references with safe filters**, using full DNs matching attribute semantics and appropriate search bases.
- **Modify individual member values**, avoiding replacing the entire `member` list; handle cases where refint already updated it and use idempotent retries.
- **No global transaction** spans a rename, multiple groups, and external non-LDAP databases; design reconciliation, auditing, and recovery procedures.
- **Test against a real directory** to confirm whether the server updates refint, enforces ACLs/schemas, and preserves identity as expected.

## References

1. [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511.html) — Modify DN and Modify Operation.
2. [RFC 4512 — LDAP: Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512.html) — DNs, entries, attributes, and schemas.
3. [RFC 4519 — LDAP Schema for User Applications](https://www.rfc-editor.org/rfc/rfc4519.html) — `member`, `groupOfNames`, `uniqueMember`, and DN-valued attributes.
4. [Spring LDAP — LdapTemplate API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html) — `rename`, `modifyAttributes`, and `search`.
5. [Spring LDAP — Object-Directory Mapping](https://docs.spring.io/spring-ldap/reference/odm.html) — `@Id`, `@DnAttribute`, and entity updates.
6. [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/) — repositories and entity mapping.
7. [OpenLDAP Administrator's Guide — Referential Integrity Overlay](https://www.openldap.org/doc/admin26/overlays.html) — configuring the `refint` overlay and deployment limitations.
8. [Spring Security — LDAP Authentication](https://docs.spring.io/spring-security/reference/servlet/authentication/passwords/ldap.html) — group lookups and authority mapping.
9. [RFC 4514 — String Representation of Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514.html) and [RFC 4515 — String Representation of Search Filters](https://www.rfc-editor.org/rfc/rfc4515.html).
