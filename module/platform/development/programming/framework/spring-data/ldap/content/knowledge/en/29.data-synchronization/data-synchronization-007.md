# Distinguishing Delete, Disable, Rename, and Move Operations on Entries

## 1. Four Actions That Look Similar in the UI but Are Very Different in LDAP

In an HR management system, an administrator might choose **Delete Account**, **Disable**, **Change Username**, or **Transfer Department**. In the UI, all of them look like a "user update." In an LDAP directory, however, they carry very different semantics:

- **Delete:** removes the entry from the LDAP tree via a Delete operation.
- **Disable:** retains the entry while applying a policy that prevents the account from logging in or stops systems from using it; **there is no single universal disable attribute across all LDAP servers**.
- **Rename:** changes the entry's RDN via a Modify DN operation, such as `uid=linh` to `uid=linh2`.
- **Move:** changes the parent DN via Modify DN, such as from `ou=engineering` to `ou=finance`.

In the **SPRING_DATA_LDAP** module, applications use Spring Data LDAP `LdapRepository`/ODM and Spring LDAP `LdapTemplate` for searching, `objectClass`/schema mapping, CRUD, DN updates, safe filters, and directory testing. Specifically in the **Data Synchronization** chapter, picking the wrong one among these four actions can lead to accidentally deleting accounts, creating duplicate records, breaking group references, or re-granting access to an account that should have stayed locked.

### Learning Objectives

After this lesson, you will be able to:

1. Clearly distinguish the impact on **entry, DN, authentication, group membership, identifiers, and downstream systems**.
2. Map the four operations to LDAP Delete, Modify, Modify DN, and directory-specific disablement policies.
3. Use `LdapTemplate.unbind`, `modifyAttributes`, and `rename` for their proper purposes.
4. Distinguish `@Id Name`, `@DnAttribute`, `entryUUID`, and `objectGUID` during synchronization.
5. Handle cases where an entry **leaves the search scope** without jumping to the conclusion that it was deleted.
6. Design sync events, checkpoints, idempotent processing, logical deletion, reconciliation, and auditing.
7. Build integration tests covering both allowed and rejected cases without touching the production directory.

## 2. Example Tree and Quick Comparison Table

Suppose the directory is:

```text
dc=example,dc=org
├── ou=people
│   ├── ou=engineering
│   │   ├── uid=linh
│   │   └── uid=an
│   └── ou=finance
├── ou=groups
│   ├── cn=developers
│   └── cn=admins
└── ou=service-accounts
    └── uid=svc-sync
```

User Linh:

```ldif
dn: uid=linh,ou=engineering,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: linh
cn: Linh Nguyen
sn: Nguyen
mail: linh@example.org
```

The `developers` group may contain DN references:

```ldif
dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: developers
member: uid=linh,ou=engineering,ou=people,dc=example,dc=org
member: uid=an,ou=engineering,ou=people,dc=example,dc=org
```

| Action | LDAP Operation / Policy | Entry Remains? | DN Changes? | Automatically Blocks Login? |
| --- | --- | --- | --- | --- |
| **Delete** | Delete (`DelRequest`) | No longer exists as a regular entry after Delete succeeds; server may have vendor-specific tombstones/retention. | DN no longer points to the old entry. | No entry left to bind by old DN; impact on external tokens/sessions depends on the system. |
| **Disable** | Modify a flag/policy **supported by the server/app** | Yes. | Usually no. | **Only when** the authentication system actually enforces the policy. |
| **Rename** | Modify DN: new `newrdn` | Yes, under the new name. | Yes, RDN changes. | Not by default; login privileges and identifiers must be evaluated separately. |
| **Move** | Modify DN: new `newSuperior` | Yes, under the new OU. | Yes, parent DN changes. | Not by default; inherited ACLs/groups may change effect. |

**Key takeaway:** `rename` or `move` is not "delete and recreate another user" under standard LDAP semantics. However, a **framework implementation** or workflow that substitutes Delete+Add can lose identity/metadata, so you must verify the exact API used.

## 3. Distinguishing DN from Stable Identifiers

A **DN** is a hierarchical name describing *where an entry lives*, for example:

```text
uid=linh,ou=engineering,ou=people,dc=example,dc=org
```

A DN consists of multiple **RDNs**:

```text
uid=linh,ou=engineering,ou=people,dc=example,dc=org
^^^^^^^^ ^^^^^^^^^^^^^^ ^^^^^^^^^ ^^^^^^^^^^^^^^^^^
user RDN  dept RDN      people RDN  naming context
```

The `uid` value is an identifying attribute in applications, though not necessarily unique across all naming contexts. A DN can **change** on rename or move.

Some directories provide relatively stable entry identifiers:

- **`entryUUID`:** operational attribute per RFC 4530, commonly used in LDAP servers like OpenLDAP; readability and lifecycle depend on the server.
- **`objectGUID`:** Active Directory object identifier attribute, typically read in binary form; **differs in type/format** from `entryUUID`.
- **Business ID:** a system-issued stable key, such as `employeeId`, trustworthy only with uniqueness, non-reuse, and write-control rules.

### 3.1. Why Shouldn't DN Be the Sole Primary Key of a Replica?

```text
Before:
  stableId=8f... , DN=uid=linh,ou=engineering,ou=people,...

After changing departments:
  stableId=8f... , DN=uid=linh,ou=finance,ou=people,...
```

If a downstream database stores `DN` as the primary key and syncs via "old DN disappeared + new DN appeared," it can create **two accounts** or lose history. With reliable events and a stable identifier, the system should update the **DN path** on the same object instead of defaulting to creating a new identity.

**Never** assume `entryUUID` is preserved when a program performs Delete+Add: a recreated entry is usually a new object. When syncing across directories without a shared identifier, a dedicated, controlled correlation key is required.

## 4. Deleting an Entry: Delete Removes the Object

### 4.1. LDAP Delete Semantics

Per RFC 4511, `DeleteRequest` carries the DN of the entry to remove. Under normal conditions:

- If the entry exists, is a **leaf**, and the bind account has delete permission, the server can delete it successfully.
- If the entry has **subordinate entries**, standard Delete is rejected (`notAllowedOnNonLeaf`), unless a special control/feature or recursive client delete is used.
- If the DN does not exist, the server may return `noSuchObject`.
- If ACLs disallow it, the server may return `insufficientAccessRights`.
- Servers/applications may implement tombstones, soft-delete, or custom retention—**not universal behavior across all LDAP servers**.

### 4.2. Spring LDAP: `unbind`

```java
import javax.naming.Name;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

Name dn = LdapNameBuilder.newInstance("ou=engineering,ou=people")
    .add("uid", "lab-user")
    .build();

// Test-directory example only, for a single leaf entry:
ldapTemplate.unbind(dn);
```

If `spring.ldap.base=dc=example,dc=org`, `dn` above is a **relative DN**. Do not append `dc=example,dc=org` a second time.

Spring LDAP also provides `unbind(Name, boolean recursive)`. **Avoid `recursive=true` in routine user-account deletion**: if the target DN happens to be an OU, it can wipe the entire subtree. Restrict roles/ACLs, validate DNs, and require explicit approval for any multi-entry deletion.

### 4.3. Repository Delete

ODM entity:

```java
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.DnAttribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=engineering,ou=people",
    objectClasses = {"top", "person", "organizationalPerson", "inetOrgPerson"}
)
public class PersonEntry {
    @Id private Name dn;
    @DnAttribute(value = "uid", index = 0)
    @Attribute(name = "uid")
    private String uid;
    @Attribute(name = "cn")
    private String cn;
    @Attribute(name = "sn")
    private String sn;

    public PersonEntry() {}
    // Add getters/setters in actual implementation.
}
```

```java
import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository extends LdapRepository<PersonEntry> {
}

// Once the entry Name is known and deletion is approved:
// personRepository.deleteById(dn);
```

`deleteById` is repository CRUD, not a soft-delete. It does not automatically update SQL databases, terminate application login sessions, or fix groups referencing that DN.

### 4.4. Deleting Does Not Instantly Revoke All Access

Even after an entry is deleted, another system may already have:

- Issued a valid **access token** or cached session.
- Synced the user to its own database and not yet received the delete event.
- Stored independent groups/ACLs that are not updated automatically.
- Cached positive authorization grants in a downstream application.

Thus an offboarding workflow must account for **revoking tokens, sessions, secrets, and downstream permissions**, rather than calling `ldapTemplate.unbind` and considering the job done.

## 5. Disabling: Keeping the Entry While Blocking Designated Capabilities

Standard LDAP **does not define a single "disable user" operation applicable to all directories**. Disablement is typically:

1. A **server-specific** authentication attribute/policy enforced by the server during Bind or account checks.
2. A **business** status attribute read and enforced by applications to block usage.
3. A combination of both, paired with revoking sessions/tokens and downstream access.

### 5.1. "Marked Inactive" Differs from "Unable to Bind"

Suppose an application has a schema extension allowing:

```ldif
appAccountState: disabled
```

If a client writes this field while **the authentication server and other apps ignore it**, the user can still log in normally. In this lesson, `appAccountState` is a **hypothetical custom schema attribute**, not a built-in standard LDAP attribute; you cannot write it to an `inetOrgPerson` entry unless the directory permits it.

Conversely, a directory with its own account-locking mechanism can reject Bind **without deleting the entry**. Downstream systems must still be configured to read the status and reject operations as needed.

### 5.2. Example Disablement Policies by Directory Type

| Directory / Application | Mechanism to Consider | What Not to Assume |
| --- | --- | --- |
| **Active Directory** | `ACCOUNTDISABLE = 0x0002` bit on `userAccountControl`. | Never overwrite all flags with a hardcoded number; preserve existing bits. |
| **OpenLDAP with `ppolicy`** | Password/account policy mechanisms, including overlay-managed lock state and operational rules. | There is no built-in generic `accountDisabled=true` across every OpenLDAP instance. |
| **Directory with custom schema** | Admin-provisioned status attribute enforced by server/app policy. | Merely storing a `status` field in LDAP does not automatically reject Bind. |
| **Spring Boot application** | Check status prior to authorization/projection, while revoking sessions/tokens per policy. | `@PreAuthorize` does not modify LDAP server rights or auto-revoke issued tokens. |

**Active Directory note:** to disable an account, **set** bit `0x0002` in the existing `userAccountControl` value:

```java
int ACCOUNTDISABLE = 0x0002;
int currentFlags = 0x0200;    // Simple example: NORMAL_ACCOUNT.
int disabledFlags = currentFlags | ACCOUNTDISABLE;
// disabledFlags = 0x0202 in this example.
```

Never write `0x0202` blindly for every object: different accounts carry different flags. Reading and issuing REPLACE on flags also risks a **lost update** if another actor modifies flags concurrently. In production, use proper AD management/policy workflows with permission and concurrency checks rather than taking a global admin bind shortcut.

### 5.3. Spring LDAP Example Updating a Business Status

Applies only if the test directory defines and permits `appAccountState` and the application actually enforces that status:

```java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;
import org.springframework.ldap.support.LdapNameBuilder;

Name dn = LdapNameBuilder.newInstance("ou=engineering,ou=people")
    .add("uid", "lab-user")
    .build();

ModificationItem disabled = new ModificationItem(
    DirContext.REPLACE_ATTRIBUTE,
    new BasicAttribute("appAccountState", "disabled")
);

ldapTemplate.modifyAttributes(dn, new ModificationItem[] {disabled});
```

This Modify operation **preserves the DN and entry**. It **only writes an attribute** and is not yet proof that LDAP Bind is blocked. To verify true disablement, run an integration test against the directory's and application's **authentication mechanism**: attempt auth per policy, confirm rejection, then re-test after re-enabling if allowed by the workflow.

### 5.4. Disable and Re-Enable

One reason to prefer disable over delete is preserving:

- The DN, `entryUUID`/`objectGUID`, and permitted historical attributes.
- Business associations and audit mechanisms (depending on product and policy).
- Ability to re-enable the user via an approval workflow.

However, **recoverability does not mean keeping all data forever**. Define retention, privacy, read-access, and eventual deletion policies once data is no longer needed.

### 5.5. Moving an Entry to `ou=disabled` Is Not a Universal Locking Mechanism

```text
Before: uid=linh,ou=people,dc=example,dc=org
After:  uid=linh,ou=disabled,dc=example,dc=org
```

This is a **Move (Modify DN)**. It disables access **only if** the authentication/authorization mechanism is configured to reject entries under the new OU or enforces an equivalent policy. If Bind by DN in the new OU still succeeds and the password isn't blocked, the account **can still log in**.

Therefore, describe moving to a disabled OU as a **specific deployment convention**, not the definition of "disable."

## 6. Renaming: Modify DN Changing the RDN

Suppose an employee's UID changes from `linh` to `linh2` while remaining in the engineering department.

```text
Before:
  uid=linh,ou=engineering,ou=people,dc=example,dc=org

After:
  uid=linh2,ou=engineering,ou=people,dc=example,dc=org

Parent DN stays the same; the entry's RDN changes.
```

### 6.1. Protocol: `ModifyDNRequest`

RFC 4511 defines:

```text
ModifyDNRequest {
  entry:        old DN
  newrdn:       new RDN
  deleteoldrdn: BOOLEAN
  newSuperior:  new parent DN (optional)
}
```

When only renaming within the same OU:

```text
entry        = uid=linh,ou=engineering,ou=people,dc=example,dc=org
newrdn       = uid=linh2
deleteoldrdn = TRUE
newSuperior  = (none)
```

`deleteoldrdn` determines whether the old RDN attribute value is removed from the entry (per LDAP semantics) or retained. This distinguishes the **DN path** from the entry's **attribute value set**. Never assume every JNDI provider or server shares the same default when the client omits the flag; verify configuration/methods and actual outcomes.

### 6.2. Spring LDAP `rename`

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

Name oldDn = LdapNameBuilder.newInstance("ou=engineering,ou=people")
    .add("uid", "linh")
    .build();

Name newDn = LdapNameBuilder.newInstance("ou=engineering,ou=people")
    .add("uid", "linh2")
    .build();

ldapTemplate.rename(oldDn, newDn);
```

`LdapTemplate.rename(Name, Name)` is the API provided by Spring LDAP to rename/move an entry. Across most JNDI LDAP implementations, it executes a rename/Modify DN operation rather than **the client creating a new entry and deleting the old one**. Verify server constraints, parent OU, `deleteOldRdn`, ACL permissions, and group members holding the old DN.

**Do not** rename `uid` solely via:

```java
// Insufficient to rename the entry:
ldapTemplate.modifyAttributes(oldDn, new ModificationItem[] {
    new ModificationItem(
        DirContext.REPLACE_ATTRIBUTE,
        new BasicAttribute("uid", "linh2"))
});
```

Modifying the `uid` attribute does not automatically change the DN `uid=linh,...`. This can violate naming constraints, trigger schema errors, or fail synchronization requirements.

### 6.3. Does Renaming Always Mean Changing Username?

Not necessarily. In some systems the login username is `uid`; in others it is `sAMAccountName`, `userPrincipalName`, or another ID. Therefore, after Modify DN, check:

- Did the login attribute used by the application change?
- Does the login search filter need updating?
- Do group memberships or ACLs storing full DNs need updating?
- Are client caches holding the old DN invalidated?
- Was the entry's stable ID preserved?

Never equate **changing an RDN** with **changing every application identifier**.

## 7. Moving: Modify DN Changing the Parent DN

Suppose Linh transfers from engineering to finance while keeping her UID.

```text
Before:
  uid=linh,ou=engineering,ou=people,dc=example,dc=org

After:
  uid=linh,ou=finance,ou=people,dc=example,dc=org

RDN = uid=linh stays the same; parent DN changes.
```

### 7.1. Spring LDAP Move via `rename`

```java
Name oldDn = LdapNameBuilder.newInstance("ou=engineering,ou=people")
    .add("uid", "linh")
    .build();

Name newDn = LdapNameBuilder.newInstance("ou=finance,ou=people")
    .add("uid", "linh")
    .build();

ldapTemplate.rename(oldDn, newDn);
```

At the LDAP protocol level, this uses `ModifyDNRequest` with `newSuperior` pointing to the new parent (if supported by the server). The Java API method name remains `rename` even though the business operation is a **move**.

For a move to succeed:

1. Target parent OU `ou=finance,...` must exist and allow that entry type.
2. The bind account's ACLs must grant the necessary permissions on both source and target branches.
3. The new DN must not already be occupied by another entry.
4. The directory/backend must support moves within the requested scope; moving across naming contexts/servers may not be supported.
5. OU-inherited policies, groups, and downstream systems must be evaluated after the move.

### 7.2. Moving Can Change Permissions Even Though the Account Still Exists

```text
ou=engineering
  ACLs allow reading engineering records, with specific rules

ou=finance
  ACLs restrict financial data, with different inherited rules
```

If the server applies ACLs by subtree/parent, a move can change **read/write permissions**. Some systems scope user lookups by OU, so a move can make a user **leave one search scope and appear in another** without ever being deleted.

Having a `department` attribute in the data model **does not imply** an OU move. An organization may update the `department` attribute while keeping the DN fixed; follow the business contract rather than guessing.

### 7.3. Never Move Across Two Servers with One Command If the Topology Does Not Support It

If A and B are two LDAP servers with independent naming contexts, `ldapTemplate.rename` may return a referral or error instead of actually moving the entry. Cross-directory migration usually requires **provisioning on B, verifying, migrating dependencies, deprovisioning on A**, and reconciling—which is **multiple operations**, not automatically atomic.

During migration, never claim stable IDs are preserved if the process actually creates a new entry on B. You may need a business correlation key or an old-to-new ID mapping.

## 8. LDIF Syntax to Distinguish Modify, Modify DN, and Delete

LDIF change records make each intent explicit. The examples below are **for test directories only**—never run them against real users.

### 8.1. Disabling via a Custom Attribute

Requires the directory to define and permit `appAccountState`:

```ldif
dn: uid=lab-user,ou=engineering,ou=people,dc=example,dc=org
changetype: modify
replace: appAccountState
appAccountState: disabled
```

This is **Modify attributes**, not LDAP Delete or Modify DN. It blocks login only when the authentication policy evaluates that attribute.

### 8.2. Rename

```ldif
dn: uid=lab-user,ou=engineering,ou=people,dc=example,dc=org
changetype: modrdn
newrdn: uid=lab-renamed
deleteoldrdn: 1
```

Only changes the RDN; the parent stays the same.

### 8.3. Move

```ldif
dn: uid=lab-renamed,ou=engineering,ou=people,dc=example,dc=org
changetype: moddn
newrdn: uid=lab-renamed
deleteoldrdn: 1
newsuperior: ou=finance,ou=people,dc=example,dc=org
```

Moves the parent to finance; `newrdn` retains `uid=lab-renamed`.

### 8.4. Delete

```ldif
dn: uid=lab-renamed,ou=finance,ou=people,dc=example,dc=org
changetype: delete
```

This deletes the entry. Tools like `ldapmodify` can apply LDIF change records in supported syntax using an authorized test account. Never bundle all of these records into a production script just to "test things out."

### 8.5. Verifying After Each Operation

```bash
ldapsearch -LLL -x \
  -H "ldaps://ldap-test.example.org:636" \
  -D "uid=svc-reader,ou=service-accounts,dc=example,dc=org" -W \
  -b "uid=lab-renamed,ou=finance,ou=people,dc=example,dc=org" \
  -s base "(objectClass=*)" dn uid cn sn
```

`ldapsearch -b` takes a **full DN**, unlike `LdapTemplate` when `ContextSource.base` is configured. An empty Search result under the reader account **does not by itself prove** the entry was deleted: ACLs could hide it or the DN may have changed.

## 9. Implications for Data Synchronization

A synchronization system may use LDAP as a source to update a SQL database, search index, cache, CRM, or IAM. Every action must map to a business event with clear semantics.

| Scenario | Sync Event to Emit | Appropriate Downstream Action |
| --- | --- | --- |
| Physical delete | `DELETE` or `DEPROVISION` per policy, tagged with stable ID. | Revoke access; delete/hide/retain record per retention and privacy policies. |
| Disable | `DISABLE` or `STATUS_CHANGED`. | Block access, revoke sessions/tokens; preserve identity if required. |
| Rename | `RENAME` with old DN/new DN and stable ID. | Update DN and login/name refs if needed; do not create a new user when stable ID matches. |
| Move | `MOVE` with old parent/new parent and stable ID. | Update location, scope, ACL/group refs, and related policies. |
| Recreate after delete | `CREATE` with new ID (if directory issues a new ID). | Do not auto-link to old identity merely because UID/DN was reused. |

### 9.1. Why "No Longer in Search Results" Is an Ambiguous Signal

Suppose the sync job searches:

```text
base   = ou=engineering,ou=people,dc=example,dc=org
filter = (objectClass=inetOrgPerson)
```

Yesterday the job saw `uid=linh,ou=engineering,...`. Today it does not. Possible causes:

1. The user was **deleted**.
2. The user was **moved** to `ou=finance`.
3. The user was **renamed** or had an attribute edited so the filter no longer matches.
4. LDAP ACLs changed, hiding the entry from the sync account.
5. The Search timed out, mishandled a page/cookie, or failed to follow a referral.
6. A replica lagged, the directory had an outage, or the query hit a different server.

If the job treats every absence as a Delete and immediately deletes the SQL row, **data loss and erroneous revocation** easily follow.

### 9.2. When Moving Out of Scope, the Receiver May See Only Delete

Under RFC 4533, an entry leaving **the synchronized content scope** can appear as a **delete** state within that sync session's scope even though the object still exists in another branch. When an entry moves into a new scope, the receiver may see `add`.

Therefore, **a delete event from a synchronized result set is not necessarily a real LDAP Delete**. Distinguish:

- **Out-of-scope removal:** entry no longer belongs to the tracked set.
- **Physical deletion:** entry was actually deleted from the directory.
- **Policy hide:** entry disappears from results due to ACLs/filters.

To recognize moves, you need a stable ID and change metadata or query scope broad enough within authorized permissions.

## 10. Incremental Sync and Detecting Each Change Type

### 10.1. `modifyTimestamp` Polling Has Limits

A simple job might search for entries with `modifyTimestamp` greater than or equal to a watermark:

```text
(&(objectClass=inetOrgPerson)(modifyTimestamp>=20261126000000Z))
```

Relying solely on `modifyTimestamp` is usually **insufficient**:

- Deleted entries **are no longer returned by regular Searches**.
- Entries moved outside the base DN vanish from the old scope.
- Server timestamp granularity, replication lag, or ACLs can yield incomplete data.
- Operational attribute timestamps are directory-dependent and should not be treated as a standard change log.
- If a checkpoint stores only the maximum timestamp without overlap, concurrent updates sharing the same timestamp can be missed.

This is why systems need a change feed/changelog or **reconciliation**, not just a timestamp search query.

### 10.2. LDAP Sync Control (RFC 4533)

RFC 4533 describes the **LDAP Content Synchronization Operation** with:

- `refreshOnly`: fetches a snapshot or changes since a `syncCookie`.
- `refreshAndPersist`: receives an initial refresh followed by continuous updates as content changes.
- `syncUUID`: correlates events to a stable ID within supported server scope.
- `add`, `modify`, `delete`, and `present` states plus additional protocol messages.

**RFC 4533 is not built into every LDAP server and does not mean `LdapRepository` provides a universal `watch()`.** Verify server control support, version, ACLs, and handling of cookies, reconnects, and resyncs.

### 10.3. Active Directory DirSync and Other Mechanisms

Active Directory offers the **DirSync control** and its own change/deleted-object mechanisms, distinct from the RFC 4533 LDAP Sync protocol. `uSNChanged` has semantics bound to a specific domain controller, not a global counter shared across all replicas.

Other directories may offer changelogs, persistent search, event streams, or administrative APIs. Choose mechanisms based on the **actual vendor and configuration**, not merely because a server "speaks LDAPv3."

### 10.4. Cookies and Checkpoints: Advance Only After Safe Application

Conceptual sync pipeline:

```text
Source LDAP --event(cookie, stableId, change)-->
   parse/validate
     -> deduplicate/idempotence
       -> update target database
         -> commit target
           -> persist checkpoint/cookie
```

**Never update the checkpoint before durably saving target data.** If a worker crashes after receiving an event but before applying it, and the cookie has already advanced, that event can be skipped on restart.

With a transactional target, persist the checkpoint and data changes in the same transaction. When the target lacks a shared transaction, use idempotent workflows, retries, dead-letter/poison-event handling, and reconciliation. Some protocols specify exact rules on when a cookie reflects state—follow the contract of your specific sync mechanism.

## 11. Tombstones, Recycle Bin, and Soft Delete

Three easily confused concepts:

| Concept | Nature | Standardized Across All LDAP Servers? |
| --- | --- | --- |
| **LDAP Delete** | Operation instructing the server to remove an entry. | Yes, per RFC 4511. |
| **Application soft delete** | Application keeps the entry/record while marking it inactive. | No; must design schema/policy yourself. |
| **Tombstone / Deleted Objects / Recycle Bin** | Server mechanism retaining traces or deleted objects for sync/recovery. | No; schema, read permissions, and retention are vendor-dependent. |

Even if a directory supports tombstones, that **does not** mean:

- Clients can routinely Search tombstones with ordinary filters.
- Every old attribute remains intact for restoration.
- Tombstones live forever or guarantee rolling back every operation.
- An LDAP repository automatically performs a "soft delete" on `deleteById`.

Active Directory tombstones, OpenLDAP `accesslog`/overlays, and similar mechanisms differ in semantics. Do not write code assuming an `isDeleted` attribute exists across all LDAP servers if the server does not support it.

### 11.1. Data Retention and Deprovisioning Workflow

A typical sequence:

```text
1. Disable login / usage rights.
2. Revoke sessions/tokens/API keys and related group permissions.
3. Sync DISABLED state to dependent systems.
4. Wait per retention/approval policy.
5. Delete entry when eligible and emit DELETE event.
6. Reconcile, audit, and purge/mask downstream data per policy.
```

This sequence is a **business pattern**, not a mandatory protocol rule. Security or legal mandates may require different deletion timing; retention periods and restoration processes must be defined by organizational policy.

## 12. DN-Valued References: Group Membership and Referential Integrity

In LDAP, `groupOfNames.member` typically stores **full DNs**:

```ldif
dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: developers
member: uid=linh,ou=engineering,ou=people,dc=example,dc=org
member: uid=an,ou=engineering,ou=people,dc=example,dc=org
```

When `uid=linh` is renamed/moved:

```text
OLD member:
  uid=linh,ou=engineering,ou=people,dc=example,dc=org

NEW DN:
  uid=linh,ou=finance,ou=people,dc=example,dc=org
```

### 12.1. Does the Server Automatically Fix `member`?

**There is no universal guarantee in the LDAP protocol** that every attribute holding DNs will be updated by the server when an entry is renamed, moved, or deleted.

- **OpenLDAP** provides the `refint` (referential integrity) overlay, configurable to update/remove DN references in selected attributes on `modrdn`/delete; **it is not always enabled**.
- **Active Directory** has system-managed linking mechanisms/linked attributes, which cannot be generalized to arbitrary custom DN-valued attributes or cross-directory references.
- Applications storing DNs in SQL/Redis/JWTs outside LDAP usually must **update or invalidate them themselves**.

**Never** assume `LdapTemplate.rename(...)` automatically fixes references in every group or service. Verify on the real server and reconcile downstream.

### 12.2. Example Updating a `member` Value When the Server Does Not Handle It Automatically

If directory governance approves the application updating the group itself, you can send a two-part `ModifyRequest`:

```java
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

ModificationItem[] changeMembership = {
    new ModificationItem(
        DirContext.REMOVE_ATTRIBUTE,
        new BasicAttribute("member", oldFullDn.toString())
    ),
    new ModificationItem(
        DirContext.ADD_ATTRIBUTE,
        new BasicAttribute("member", newFullDn.toString())
    )
};
ldapTemplate.modifyAttributes(groupDn, changeMembership);
```

`oldFullDn` and `newFullDn` are **full DNs** safely retrieved/constructed, while `groupDn` is a relative DN if `ContextSource.base` is configured. A `ModifyRequest` with multiple `ModificationItem` entries on the **same group entry** is atomic per RFC 4511; it **does not create an atomic transaction** across renaming the user and updating the group.

Note that the server might have already updated `member` itself; in that case, removing the old value may return `noSuchAttribute`. Design policies around server capabilities, re-read/reconcile, and avoid running two competing mechanisms.

### 12.3. Groups with Mandatory Members

`groupOfNames` typically marks `member` as a **MUST** attribute. If the last member entry in a group is deleted and an overlay/application removes the final `member` value, the server may reject it on schema grounds. Do not "fix" this by deleting the group or disabling schema checks; use an appropriate group class/policy or an approved valid membership-retention rule.

## 13. Spring Data LDAP Repositories and ODM: Do Not Confuse Update with Rename

An ODM entity holds the DN via `@Id Name` and may map RDN components via `@DnAttribute`:

```java
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.DnAttribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(base="ou=engineering,ou=people",
       objectClasses={"top","person","organizationalPerson","inetOrgPerson"})
public class SyncedPerson {
    @Id private Name dn;
    @DnAttribute(value="uid", index=0)
    @Attribute(name="uid")
    private String uid;
    @Attribute(name="cn") private String cn;
    @Attribute(name="sn") private String sn;
    public SyncedPerson() {}
    // Required getters/setters.
}
```

With `LdapRepository.save(entity)`, verify the framework version and how entities are identified; **never** assume `save` guarantees an atomic Modify DN or a safe migration workflow.

### 13.1. Special Note on `LdapTemplate.update(entity)`

Spring LDAP Javadoc notes that when the mapper calculates a DN from `@DnAttribute` that differs from `@Id`, `LdapTemplate.update(Object)` may execute an **unbind followed by a bind** at the new DN rather than a single LDAP Modify DN. This has serious consequences:

- There is a window where the entry at the old DN is gone while the new entry is not yet created.
- Potential loss of `entryUUID`/metadata or creation of a new identity depending on the directory.
- Risk of failure between the two steps requiring compensation.
- Cannot assume referential integrity of a standard rename is preserved.

Therefore, for **renames/moves that must preserve identity**, prefer `LdapTemplate.rename(oldDn,newDn)` or a server/framework-verified approach, then handle attribute/mapping updates separately per business rules. **Never assume** from the name `update` that it performs an atomic Modify DN.

### 13.2. Distinguishing the APIs

| API | Purpose | Warning |
| --- | --- | --- |
| `ldapTemplate.modifyAttributes(dn, mods)` | Modifies attributes of an existing entry. | Does not change DN/OU automatically; not a standard disable. |
| `ldapTemplate.rename(oldDn, newDn)` | Changes RDN or parent DN (Modify DN per provider). | Requires Move/Rename rights, valid parent, and reference handling. |
| `ldapTemplate.unbind(dn)` | Deletes an entry. | Destroys the entry within scope; not a soft delete. |
| `ldapTemplate.update(entity)` | ODM entity update; may handle DN changes per framework logic. | **Check implementation**; differs from direct Modify DN. |
| `repository.save(entity)` | Persists entity per Spring Data LDAP semantics. | Does not automatically enforce retention, soft delete, or distributed transactions. |

## 14. Designing Sync Events Around Stable IDs

An application-defined event model might look like:

```json
{
  "eventId": "evt-20261126-0042",
  "source": "corporate-directory",
  "stableId": "6d4a1fb8-7e24-4a91-9f7e-06757a42ea00",
  "kind": "MOVE",
  "oldDn": "uid=linh,ou=engineering,ou=people,dc=example,dc=org",
  "newDn": "uid=linh,ou=finance,ou=people,dc=example,dc=org",
  "sourceVersion": "opaque-source-position"
}
```

This is an **illustrative application-designed event schema**, not JSON natively emitted by the LDAP protocol. `sourceVersion` must preserve the source's format (cookie/USN/sequence) if present; never assume all sources use the same numeric type.

### 14.1. Consumer Invariants

A sound downstream consumer ensures:

- **Stable ID stays unchanged** when only the DN changes, provided the directory supplies stable identity and the operation preserves the entry.
- **Delete is never conflated with Move** when two events share the same stable ID.
- **Disable is never conflated with Delete**: auth status changes while records may remain for audit/retention.
- **Duplicate events cause no duplicate effects**: consumer is idempotent by `eventId`/source position and target state.
- **Out-of-order events do not overwrite newer state**: apply appropriate source sequence/version checks.
- **Never resurrect a disabled/deleted user** just because a stale snapshot arrives late.
- **Checkpoints advance only after durable target persistence**.

### 14.2. Downstream State Table

| Stable ID | Current DN | Active | Deleted | Meaning |
| --- | --- | --- | --- | --- |
| U1 | `uid=linh,ou=engineering,...` | true | false | Initial state. |
| U1 | `uid=linh,ou=engineering,...` | false | false | Disabled; still the same entity. |
| U1 | `uid=linh2,ou=engineering,...` | false | false | Renamed; not re-enabled automatically. |
| U1 | `uid=linh2,ou=finance,...` | false | false | Moved; no new ID created. |
| U1 | (null or retain final DN for audit) | false | true | Deleted per target policy. |

These `Active/Deleted` columns are a **downstream application model**, not standard LDAP attributes.

## 15. Diagram of a Safe Offboarding Workflow

```mermaid
flowchart TD
    A[Receive termination request] --> B{Authenticated and approved?}
    B -- No --> X[Reject and audit]
    B -- Yes --> C[Disable login access]
    C --> D[Revoke tokens and sessions outside LDAP]
    D --> E[Sync DISABLED to target systems]
    E --> F{Retention period expired?}
    F -- No --> G[Retain entry per policy and audit]
    F -- Yes --> H[Controlled entry deletion]
    H --> I[Sync DELETE and reconcile references]
    I --> J[Record outcome and verify]
```

Design notes:

1. **Offboarding is not a single Delete button.** The workflow spans multiple systems.
2. Each step can fail independently. Maintain intermediate states/retries; do not assume ACID across LDAP, SQL, and token providers.
3. If LDAP Disable succeeds but downstream fails to receive the event, **do not re-enable** just because sync errored; flag for reconciliation.
4. If Delete occurred while downstream still holds a record, reconciliation by stable ID and retention policy must catch it.
5. Never write raw credentials, sensitive full DNs, or password values into public audit logs.

## 16. Common Errors and Diagnostics

| Symptom | Likely Cause | Resolution |
| --- | --- | --- |
| `NoPermissionException` / LDAP code 50 | Bind account lacks Delete/Modify/Modify DN rights or target branch ACLs. | Check permission matrix; never switch to admin to mask errors. |
| `NameNotFoundException` / code 32 | Wrong source DN, duplicated base, or entry already renamed/moved. | Check `ContextSource.base`, RDN, source scope, server. |
| `NameAlreadyBoundException` / code 68 | New DN already exists. | Resolve conflict; never delete target entry just to retry. |
| `ContextNotEmptyException` / code 66 | Attempting to Delete an OU/entry with children. | Never use recursive delete without explicit approval. |
| `SchemaViolationException` / code 65 | Rename/Move violates naming/schema, or Modify deletes a `MUST` field. | Check `objectClass`, `MUST`/`MAY`, and DN. |
| `CommunicationException` | TLS/DNS/timeout/network; unclear whether server processed the request. | Reconcile state over a fresh connection; retry with bounds. |
| Rename succeeded but group lost member | `member` reference still holds old DN. | Check `refint`/linked attributes and sync references. |
| Move caused SQL record deletion | Sync job watches only source OU and treats out-of-scope as physical delete. | Use stable ID and broad enough change tracking. |
| User disabled yet still logs in | Status attribute is display-only and unenforced by auth policy. | Configure real disablement mechanism; test bind and token revocation. |
| New user created after rename | Consumer treats DN as primary key. | Use stable ID, old/new DN mapping, and idempotent upserts. |
| `modifyTimestamp` misses deletions | Deleted entries no longer appear in normal Searches. | Use vendor Change log/Sync/DirSync or approved reconciliation. |
| LDAPS to server A works but referral to B fails | Server B's own truststore/SAN/credentials. | Check endpoint policy, TLS/PKIX, Bind, and ACLs. |

### 16.1. After a Timeout, the Operation May Have Already Succeeded

An `ldapTemplate.rename` or `unbind` call may succeed on the server while the client times out before receiving the response. When that happens:

1. Never blindly retry Delete/Move in an unbounded loop.
2. Look up **both old DN and new DN** (for Move/Rename) using an adequately authorized test principal.
3. Compare **stable IDs** to confirm whether it is the same entry.
4. For Delete, check the change feed/tombstone/audit per server capability—not just an empty search.
5. Execute compensating actions only after confirming actual state.

Never infer "entry does not exist on server" when ACLs, search filters, or replica lag might hide data.

## 17. Integration Testing: Prove Behavior, Not Just Method Calls

Unit tests with a mocked `LdapTemplate` only verify that the service **called** `rename` or `unbind`. They do not prove the server preserves IDs, updates memberships, or blocks Bind after disable. Run integration tests on an **LDAP test directory** with proper source/target OUs, schema, and ACLs.

### 17.1. Test Matrix

| Scenario | Action | Expected Result |
| --- | --- | --- |
| Delete leaf test user | `unbind(dn)` | Entry absent at old DN; change feed receives deletion if configured. |
| Delete OU with children | `unbind(ouDn)` | Rejected; subtree is not deleted. |
| Disable per real policy | Update server/app status flag | Entry remains; auth is genuinely blocked per policy. |
| Disable via fake field only | Update custom attribute ignored by auth | Test must **catch insufficient disablement**. |
| Rename within same OU | `rename(oldDn,newDn)` | Old DN gone; new DN holds entry. |
| Move across OUs on same server | `rename(oldDn,newDn)` | Entry appears under new parent. |
| Rename/Move to colliding DN | Modify DN | Server rejects; does not overwrite target entry. |
| Move to non-existent OU | Modify DN | Error; does not auto-create parent. |
| Group referencing old DN | Rename/Move | Verify whether server/overlay updates `member` or reconciliation is needed. |
| Stable ID after Modify DN | Read vendor `entryUUID`/`objectGUID` | ID preserved if operation actually retains the entry. |
| Delete+Create at same DN | Delete then bind new entry | Must not silently equate with old identity. |
| Sync scope limited to engineering | Move to finance | Must not equate out-of-scope departure with physical delete. |
| Timeout after rename | Simulate network fault in lab | Reconcile old/new DN before retrying. |
| Read-only bind account | Attempt delete/rename on fixture | Server rejects. |

### 17.2. JUnit 5 Example: Rename, Move, and Delete a Fixture

Run the following only against a test directory containing `ou=engineering,ou=people` and `ou=finance,ou=people`, using a test account authorized to create/rename/delete test entries. The test generates a random UID and cleans up afterward:

```java
package com.example.directory;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.util.UUID;
import javax.naming.Name;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.BasicAttributes;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.ldap.NameNotFoundException;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

@SpringBootTest
class DirectoryLifecycleIT {

    @Autowired private LdapTemplate ldap;

    @Test
    void renameMoveAndDeleteOnTestDirectory() {
        String originalUid = "lab" + UUID.randomUUID()
            .toString().replace("-", "").substring(0, 10);
        String renamedUid = originalUid + "2";

        Name start = name("ou=engineering,ou=people", originalUid);
        Name renamed = name("ou=engineering,ou=people", renamedUid);
        Name moved = name("ou=finance,ou=people", renamedUid);

        Attributes attributes = new BasicAttributes(true);
        Attribute classes = new BasicAttribute("objectClass");
        classes.add("top");
        classes.add("person");
        classes.add("organizationalPerson");
        classes.add("inetOrgPerson");
        attributes.put(classes);
        attributes.put("uid", originalUid);
        attributes.put("cn", "Lab " + originalUid);
        attributes.put("sn", "Test");

        Name current = null;
        try {
            ldap.bind(start, null, attributes);
            current = start;

            ldap.rename(start, renamed);
            current = renamed;
            assertThat(ldap.lookup(renamed)).isNotNull();
            assertThatThrownBy(() -> ldap.lookup(start))
                .isInstanceOf(NameNotFoundException.class);

            ldap.rename(renamed, moved);
            current = moved;
            assertThat(ldap.lookup(moved)).isNotNull();
            assertThatThrownBy(() -> ldap.lookup(renamed))
                .isInstanceOf(NameNotFoundException.class);

            ldap.unbind(moved);
            current = null;
            assertThatThrownBy(() -> ldap.lookup(moved))
                .isInstanceOf(NameNotFoundException.class);
        } finally {
            if (current != null) {
                ldap.unbind(current);
            }
        }
    }

    private static Name name(String ou, String uid) {
        return LdapNameBuilder.newInstance(ou)
            .add("uid", uid)
            .build();
    }
}
```

**Test limitation:** if Rename succeeds on the server but the network drops right before the client receives the response, `current` may still point to the old DN and cleanup can fail. Therefore, CI labs should run a reconciliation/cleanup job targeting the `lab...` prefix within the **designated test OU**, never touching real user data. The illustrative code above was not compiled or executed while authoring this document.

### 17.3. Testing Disable Must Measure Authentication Enforcement

On a directory with a real disable mechanism:

1. Create a test user with its own credentials—never use a real person's password.
2. Confirm authentication succeeds before disabling.
3. Execute the directory/policy's actual disable operation.
4. Confirm new bind/auth attempts are rejected per policy, and verify issued sessions/tokens are handled as required.
5. Confirm the entry still exists with its corresponding stable ID.
6. Re-enable/clean up after the test per policy and prevent test account abuse.

Never conclude disable succeeded simply because a query shows `status=disabled`. On many servers, account-locking policies and service accounts require dedicated permissions; never escalate LDAP privileges just to run tests.

## 18. Rules for Safe Design and Operations

### 18.1. Operation-Based Least Privilege

An employee-lookup account must **never** be allowed to call `unbind` or `rename`. If a provisioner account needs Delete/Modify DN, scope its permissions to the **exact target DN branch**, without schema-admin or privileged-group rights.

| Account | Example Permissions | Permissions That Should Not Be Granted by Default |
| --- | --- | --- |
| `svc-people-reader` | Search/read users under `ou=people`. | Delete, Modify DN, editing auth flags. |
| `svc-profile-editor` | Modify `mail`/`telephoneNumber` in approved scope. | Delete/move/RDN changes. |
| `svc-lifecycle-manager` | Disable, rename, or delete **only per approved policy and OU**. | Directory-wide admin, editing admins group, creating service accounts. |

### 18.2. Never Let Clients Submit Arbitrary DNs/OUs

An HTTP request must not be allowed to pass raw DNs:

```json
{"targetDn":"cn=admin,ou=service-accounts,dc=example,dc=org"}
```

If the use case only modifies users in `ou=people`, the backend must build DNs using `LdapNameBuilder` constrained by a **base/OU allowlist**, validating IDs, caller roles, request state, and ACLs. Keep **DN escaping** (RFC 4514) separate from **LDAP filter escaping** (RFC 4515).

### 18.3. No Automatic Distributed Transactions

```text
1. ldapTemplate.rename(oldDn,newDn)
2. update SQL user row
3. update group membership
4. publish event to Kafka
```

These four steps are not automatically an ACID transaction. If step (3) fails after (1) and (2) succeed, you need orchestration state and **reconciliation/compensation**; never try to "roll back" by assuming SQL `@Transactional` reverses LDAP Delete or Modify DN.

With Spring LDAP transaction support, dedicated compensating mechanisms and limits exist; do not treat it as a distributed ACID guarantee across LDAP, SQL, and a message broker.

### 18.4. Auditing and Monitoring

Record at minimum:

- Authenticated and authorized HTTP actor; **distinct** from the LDAP bind identity.
- Logical operation: `DISABLE`, `DELETE`, `RENAME`, `MOVE`.
- Stable ID and safe object identifier; old/new DN stored in a protected audit store if needed.
- Request ID, source version/cookie if available, timestamp, and outcome.
- Downstream sync status, retries, checkpoints, and reconciliation needs.

Never write passwords, tokens, full LDAP entries, or personal info into broad logs. Use LDAPS/StartTLS with truststore/hostname verification; avoid following unapproved referrals.

## 19. Common Mistakes

| Mistake | Consequence | Right Approach |
| --- | --- | --- |
| Calling `deleteById` to "disable." | Entry is deleted, hard to recover, identity lost. | Use a disable policy supported by server/app. |
| Setting `description=disabled` and assuming bind fails. | User may still authenticate. | Test actual auth and token mechanisms. |
| Moving to `ou=disabled` and declaring account locked. | Move only changes DN; does not lock automatically. | Configure OU policy and test enforcement. |
| Modifying `uid` attribute and assuming DN changed. | Old DN remains; naming may break. | Use Modify DN/`rename` as required. |
| Using `LdapTemplate.update(entity)` to move blindly. | May run unbind+bind, failing to preserve identity. | Inspect API/Javadoc; prefer Modify DN when needed. |
| Syncing with DN as primary key. | Rename/move causes duplicates or false delete+create. | Track stable ID and current DN separately. |
| Treating absence from search as Delete. | ACLs/filters/out-of-scope/outages also hide entries. | Combine change feed + reconciliation. |
| Using only `modifyTimestamp` to catch Deletes. | Deleted entries disappear from regular searches. | Use vendor LDAP Sync/DirSync/changelog. |
| Assuming Rename fixes all group `member` attributes. | Stale DN references may remain. | Verify `refint`/linked attributes and reconcile refs. |
| Calling `unbind(dn,true)` when deleting one user. | Can wipe an entire subtree. | Delete only leaf entries; restrict permissions/approvals. |
| Retrying Rename/Delete endlessly after timeouts. | Produces collision errors and unknown state. | Reconcile source + target before retrying. |
| Saving checkpoint before target write. | Events lost if worker crashes. | Persist after commit / idempotent apply. |
| Disabling in LDAP without revoking tokens. | Sessions stay valid. | Integrate downstream session/token revocation. |

## 20. Exercises and Checklist

### Exercises

1. Given DN `uid=linh,ou=engineering,ou=people,dc=example,dc=org`, write the resulting DN after (a) changing RDN to `uid=linh2`, (b) moving to `ou=finance`, and (c) both changing RDN and moving. Which LDAP operation handles each case?
2. Explain why updating `department=finance` does not automatically move the entry to another OU.
3. Compare `LdapTemplate.unbind`, `modifyAttributes`, and `rename` by their impact on the entry, DN, and identity.
4. Design a disable policy for (a) Active Directory and (b) OpenLDAP with a custom schema. Explain how to verify **Bind is genuinely rejected**, not just checking a status field.
5. With AD `userAccountControl` holding multiple flags, why shouldn't you write `514` directly for every user?
6. A user moves from engineering to finance; a job watching only `ou=engineering` reports Delete. How do you distinguish **out-of-scope removal** from physical deletion?
7. Design a downstream model `{stableId,currentDn,active,deleted}` and trace state transitions across Disable → Rename → Move → Delete.
8. When renaming `uid=linh`, a `groupOfNames` group still holds `member` pointing to the old DN. How would you check `refint` or other reference-management mechanisms?
9. Contrast the risks of `ldapTemplate.update(Object)` when the computed DN differs from `@Id Name` versus direct Modify DN.
10. Design an integration test that creates, renames, moves, and deletes a `lab...` fixture, including test-directory cleanup and DN checks after each step.
11. A sync job polls `modifyTimestamp` only. List at least four scenarios where this misses changes or misinterprets events.
12. Describe a checkpoint/idempotent consumer workflow when an LDAP change feed emits duplicates, out-of-order events, or encounters SQL errors.
13. Upon receiving an LDAP timeout after Rename, why can't you assume Rename failed? Which DNs and stable IDs must be queried?
14. Draw an offboarding timeline covering disable, session revocation, downstream notification, retention, deletion, and audit. At which steps is approval needed?

### Acceptance Checklist

- [ ] Understand how Delete differs from Disable, Rename, and Move in LDAP semantics.
- [ ] Do not treat `appAccountState` or `description=disabled` as standard LDAP auth mechanisms.
- [ ] Recognize `userAccountControl`/`ACCOUNTDISABLE` as Active Directory-specific.
- [ ] Distinguish a changing DN from an entry's stable identity.
- [ ] Use `LdapNameBuilder` for DNs and `LdapQueryBuilder` for filters.
- [ ] Avoid recursive deletes when unnecessary.
- [ ] Enforce ACLs per OU/entry/operation and validate HTTP caller permissions.
- [ ] Reconcile group refs and downstream records after Rename/Move.
- [ ] Never infer Delete solely from a single Search missing an entry.
- [ ] Use a change feed/reconciliation to detect deletions, out-of-scope moves, and renames.
- [ ] Advance checkpoints only after target data is safely persisted.
- [ ] Have auth verification tests after disable and LDAP integration tests on a dedicated directory.
- [ ] Have retry, audit, retention, token revocation, and recovery plans.
- [ ] Manage TLS/secrets, referrals, truststores, and hostnames securely.

## 21. References

- [RFC 4511 — LDAP Protocol](https://www.rfc-editor.org/rfc/rfc4511): DeleteRequest, ModifyRequest, ModifyDNRequest, `newrdn`, `deleteoldrdn`, `newSuperior`, and result codes.
- [RFC 4512 — LDAP Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512): DN, entry, objectClass, schema, and operational attributes.
- [RFC 4530 — LDAP entryUUID](https://www.rfc-editor.org/rfc/rfc4530): stable entry identifier where supported by the LDAP server.
- [RFC 4533 — LDAP Content Synchronization](https://www.rfc-editor.org/rfc/rfc4533): `refreshOnly`, `refreshAndPersist`, cookies, UUIDs, add/modify/delete states, and out-of-scope behavior.
- [RFC 4514 — Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514): DN representation and escaping.
- [RFC 4515 — Search Filter String Representation](https://www.rfc-editor.org/rfc/rfc4515): safe filter escaping.
- [Spring LDAP Javadoc — LdapTemplate](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html): `rename`, `unbind`, `modifyAttributes`, `update(Object)`, and `delete(Object)`.
- [Spring LDAP — Transaction Support](https://docs.spring.io/spring-ldap/reference/transaction-support.html): compensating logic for LDAP operations and transaction limits.
- [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/): repositories, ODM, and CRUD.
- [OpenLDAP Administrator's Guide — Referential Integrity Overlay](https://openldap.net/doc/admin26/overlays.html): `slapo-refint` updating references on modrdn or Delete.
- [Microsoft Learn — UserAccountControl Flags](https://learn.microsoft.com/en-us/troubleshoot/windows-server/active-directory/useraccountcontrol-manipulate-account-properties): `ACCOUNTDISABLE` bit and Active Directory flags.
- [Microsoft Learn — Active Directory Domain Services](https://learn.microsoft.com/en-us/windows-server/identity/ad-ds/): directory model, object identity, ACLs, and administration.
- [Java SE 17 — DirContext](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/directory/DirContext.html): `modifyAttributes` and JNDI rename/delete.
