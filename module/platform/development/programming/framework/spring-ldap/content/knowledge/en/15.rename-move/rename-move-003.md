# Moving an Entry to Another Parent DN in Spring LDAP

When an account changes departments or a group of records is transferred to a different organizational unit, the application often has to **move the entry to a new parent DN** in the LDAP tree. This differs from modifying a single attribute: the entry's position is part of its **Distinguished Name (DN)**. Moving entries properly requires understanding DN structure, destination validity conditions, permissions across the involved branches, and the impact on systems storing the old DN.

This lesson belongs to the **Rename and Move** chapter of **Spring LDAP**. It focuses on relocating an entry from one parent to another via the LDAP **Modify DN** operation, expressed through `LdapTemplate.rename(...)` or JNDI `DirContext.rename(...)`. These principles are also essential when applications use `LdapClient` or Object-Directory Mapping (ODM). Assume the server hosts the `dc=example,dc=org` tree and Spring LDAP's `ContextSource` is configured with that base DN.

## 1. What Does Moving an Entry Change?

Suppose user Linh initially resides in the active staff branch:

~~~text
dc=example,dc=org
├── ou=active
│   └── uid=linh
└── ou=alumni
~~~

The initial DN is:

~~~text
uid=linh,ou=active,dc=example,dc=org
~~~

When Linh moves to the alumni group, we want the tree to become:

~~~text
dc=example,dc=org
├── ou=active
└── ou=alumni
    └── uid=linh
~~~

The new DN is:

~~~text
uid=linh,ou=alumni,dc=example,dc=org
~~~

In this example:

- **The entry's RDN** remains `uid=linh`.
- **The old parent DN** is `ou=active,dc=example,dc=org`.
- **The new parent DN** is `ou=alumni,dc=example,dc=org`.
- **The full DN** changes because the path containing the parent DN changed.
- Content attributes such as `cn`, `sn`, or `mail` do not necessarily change just because the entry relocated.

This can be summarized briefly:

~~~text
oldDn = rdn + "," + oldParentDn
newDn = rdn + "," + newParentDn

oldDn: uid=linh,ou=active,dc=example,dc=org
newDn: uid=linh,ou=alumni,dc=example,dc=org
rdn:   uid=linh             (unchanged)
~~~

This is a **pure move**. If `uid=linh` is simultaneously changed to `uid=linh.nguyen`, then both an **RDN rename** and a **parent move** occur.

### Comparing Rename, Move, and Modify Attribute

| Requirement | Before → After example | Appropriate operation |
|---|---|---|
| Change RDN under same parent | `uid=linh,ou=active` → `uid=linh.nguyen,ou=active` | Modify DN / rename |
| Change parent, keep RDN | `uid=linh,ou=active` → `uid=linh,ou=alumni` | Modify DN / move |
| Change parent and RDN | `uid=linh,ou=active` → `uid=linh.nguyen,ou=alumni` | Modify DN / rename + move |
| Change email, keep DN | `mail: old@example.org` → `mail: new@example.org` | Modify attribute, not a move |
| Create a copy in a new branch | Two independent entries after operation | Separate copy/create entry workflow, not a move |

Note: shortened DNs in the table are understood to have the `dc=example,dc=org` suffix.

**An entry is not just a row moved from one table to another.** The DN both represents the name and places the entry in the tree. Consequently, after a move, any application components storing the old DN may need to be updated.

## 2. Protocol Mechanism: Modify DN and `newSuperior`

LDAPv3 defines the **Modify DN** operation (also called *ModifyDN* or *Modify RDN*) to change an entry's RDN and, if supported, move it to a new parent DN.

The logical components of the request are:

| Component | Meaning | Value in Linh's scenario |
|---|---|---|
| `entry` | Current DN of the entry to modify | `uid=linh,ou=active,dc=example,dc=org` |
| `newrdn` | RDN the entry will have at the new location | `uid=linh` |
| `deleteoldrdn` | How to handle attribute values from the old RDN when changing RDN | Boolean per business logic |
| `newSuperior` | DN of the new parent when requesting a branch move | `ou=alumni,dc=example,dc=org` |

In a **move keeping the same RDN**, `newrdn` remains `uid=linh`, while `newSuperior` changes to the target branch. Conversely, a rename within the same parent usually does not need to change `newSuperior`.

~~~mermaid
flowchart TD
    A["Identify old DN"] --> B["Choose new RDN"]
    B --> C["Choose newSuperior / target parent"]
    C --> D["Validate DN, schema, permissions, and target"]
    D --> E["Send Modify DN"]
    E --> F{"Server accepts?"}
    F -->|Yes| G["Entry at new DN"]
    F -->|No| H["Keep original or verify actual state"]
    G --> I["Reconcile references and application data"]
~~~

**Do not confuse `newSuperior` with an attribute attached to the entry.** It specifies the new parent in the protocol operation; the DN is naming information in the LDAP tree, not a regular data attribute.

### Role of `deleteOldRdn`

For scenarios **simultaneously changing the RDN**, you must understand the effect on the naming attribute. For example:

~~~text
oldDn = cn=Nguyen Van Linh,ou=active,dc=example,dc=org
newDn = cn=Tran Mai Linh,ou=alumni,dc=example,dc=org
~~~

- When choosing to **delete the old RDN value**, the `cn: Nguyen Van Linh` value used as the old RDN may be removed from the entry, provided schema constraints remain satisfied.
- When choosing to **keep the old RDN value**, the entry can retain the old name as a value of the `cn` attribute if the attribute allows multiple values.
- The `cn: Tran Mai Linh` value of the new RDN must be ensured to match the new name.

Detailed behavior with multi-valued RDNs, single-valued attributes, and schema depends on LDAP rules and server behavior. For a **move without changing the RDN**, the primary concern is the new parent; do not modify `uid` unnecessarily just to indicate that the entry moved branches.

## 3. Conditions for a Successful Move

A Modify DN request is accepted only when the server, access rights, and data satisfy the appropriate conditions.

### 3.1. The New Parent DN Must Exist

The target `ou=alumni,dc=example,dc=org` must exist and fall within the scope where the server allows moving entries. Modify DN does not automatically create missing parents.

### 3.2. The New DN Must Not Collide

If an entry already exists at:

~~~text
uid=linh,ou=alumni,dc=example,dc=org
~~~

moving Linh from another branch there will be rejected with **`entryAlreadyExists` (68)**. Never assume LDAP will overwrite the target entry or "merge" two accounts.

### 3.3. Schema and Naming Rules Must Match

Depending on the server, parent–child structures and RDNs may be governed by schema constraints or naming policies, such as rules about which entry types are allowed under a branch. Changing an RDN may require maintaining valid RDN attribute values and mandatory attributes for the object class.

An entry with `objectClass=inetOrgPerson` must satisfy the schema both before and after the move. **Moving does not fix schema-invalid data** or convert an object class from a person to a group or another organization.

### 3.4. Permissions Must Be Sufficient at Both Source and Destination

LDAP server ACLs may require permissions on the entry to be moved, the old parent, the new parent, and child creation/deletion rights. Exact permission names depend on the product (such as deleting children at the source and adding children at the destination). Read or email-edit permissions are not necessarily sufficient to move an entry.

### 3.5. Not Every Boundary Supports Moving

Some servers only allow renaming/moving within **the same naming context, partition, or administrative scope**. Moving across multiple servers or DSA boundaries should not be expected to work like a single-tree operation; it may return **`affectsMultipleDSAs` (71)** or product-specific errors.

For example, moving from `dc=example,dc=org` to `dc=other,dc=org` is not guaranteed to work by simply calling `rename`. If the goal is synchronizing between two different LDAP systems, design a dedicated workflow accounting for system attributes, passwords, ACLs, consistency, and backup/recovery requirements.

## 4. Performing a Move with `LdapTemplate.rename(...)`

Spring LDAP provides `LdapTemplate` for convenient JNDI usage and scoped context management. In API versions supporting the following signature, you can use:

~~~java
ldapTemplate.rename(oldRelativeDn, newRelativeDn);
~~~

Crucially, **both DNs must point to the same tree and fall within the base configured on `ContextSource`**.

### Complete Example: Moving a User from active to alumni

~~~java
import javax.naming.Name;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public final class EmployeeDirectory {
    private final LdapTemplate ldapTemplate;

    public EmployeeDirectory(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void moveToAlumni(String uid) {
        // ContextSource already has base DN: dc=example,dc=org.
        Name oldRelativeDn = LdapNameBuilder.newInstance()
                .add("ou", "active")
                .add("uid", uid)
                .build();

        Name newRelativeDn = LdapNameBuilder.newInstance()
                .add("ou", "alumni")
                .add("uid", uid)
                .build();

        ldapTemplate.rename(oldRelativeDn, newRelativeDn);
    }
}
~~~

In this example:

1. `oldRelativeDn` corresponds to `uid=<uid>,ou=active` relative to the `ContextSource` base.
2. `newRelativeDn` corresponds to `uid=<uid>,ou=alumni`.
3. `LdapNameBuilder` constructs the DN from RDNs and handles escaping name values; never concatenate user input directly to build DN strings.
4. `ldapTemplate.rename(oldRelativeDn, newRelativeDn)` requests modifying the entry's name/location instead of deleting and recreating it.
5. The `LdapTemplate` bean is reusable; Spring LDAP acquires and releases the appropriate context per operation.

**The sample code focuses on the LDAP operation.** A production application must validate business permissions, only permit moves between approved branches, verify current state, and update systems referencing DNs. Always use LDAPS or StartTLS with valid certificate verification when transmitting credentials or sensitive data.

### When Should You Verify the DN After Moving?

You can re-read the entry at the new DN and verify that the old DN no longer points to the previous entry. Example DN lookup in a repository:

~~~java
import javax.naming.Name;
import org.springframework.ldap.NameNotFoundException;

// Illustrated inside a method that already has ldapTemplate and newRelativeDn.
boolean destinationExists;
try {
    ldapTemplate.lookup(newRelativeDn);
    destinationExists = true;
} catch (NameNotFoundException e) {
    destinationExists = false;
}
~~~

This lookup only verifies that the entry can be read under current permissions; if not found, the cause could also be ACLs or replication status. For critical workflows, also verify immutable identifier attributes if provided by the server (e.g., `entryUUID` on supported servers, `objectGUID` on Active Directory), rather than comparing only the DN.

Do not assume a uniform immutable ID attribute exists across every type of LDAP server.

## 5. Moving Directly with JNDI and Resource Responsibility

When not using `LdapTemplate`, JNDI provides:

~~~java
ctx.rename(oldName, newName);
~~~

This API belongs to `Context`/`DirContext` and, depending on the LDAP provider, maps to the appropriate rename/move operation.

Example:

~~~java
import javax.naming.Name;
import javax.naming.NamingException;
import javax.naming.directory.DirContext;

import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.ldap.support.LdapUtils;

public final class JndiMoveExample {
    public static void move(
            ContextSource source, String uid) throws NamingException {

        Name oldDn = LdapNameBuilder.newInstance()
                .add("ou", "active")
                .add("uid", uid)
                .build();

        Name newDn = LdapNameBuilder.newInstance()
                .add("ou", "alumni")
                .add("uid", uid)
                .build();

        DirContext ctx = null;
        try {
            ctx = source.getReadWriteContext();
            ctx.rename(oldDn, newDn);
        } finally {
            LdapUtils.closeContext(ctx);
        }
    }
}
~~~

Because it manually acquires a `DirContext` from `ContextSource`, this code must **close/release the context in `finally`**. With `LdapTemplate.rename(...)`, the framework manages the context lifecycle for the call, so you do not close framework-managed contexts yourself.

If controls or highly server-specific operations are required, evaluate the appropriate JNDI API and verify the contract around connections, LDAP controls, TLS, and pooling. Never store a `DirContext` in a singleton to share across multiple threads.

## 6. Moving a Branch That Has Child Entries

Not only leaf accounts, but a **parent entry** can also be the target of a move. For example, moving an entire department:

~~~text
Before:
dc=example,dc=org
├── ou=departments
│   └── ou=engineering
│       ├── uid=an
│       └── uid=binh
└── ou=archive

After:
dc=example,dc=org
├── ou=departments
└── ou=archive
    └── ou=engineering
        ├── uid=an
        └── uid=binh
~~~

If the server supports moving non-leaf entries, **the DNs of all child entries change along with the parent DN**:

~~~text
Before:
uid=an,ou=engineering,ou=departments,dc=example,dc=org

After:
uid=an,ou=engineering,ou=archive,dc=example,dc=org
~~~

This does not mean Java has to read and rewrite every child entry manually. In a server-supported Modify DN operation, relocating a branch can propagate the DN path changes to child entries server-side. **Actual support for subtree moves, size limits, ACLs, and cross-partition operations still depends on the server.** Do not assert that every LDAP system permits moving large subtrees with a single rename command.

Several impacts to check after moving a branch:

- Applications using a user's DN as a lookup key or principal may need to fetch the new DN.
- Groups using DN attributes such as `member`/`uniqueMember` may still reference the old names.
- ACLs can depend on tree position, so effective permissions on the entry and its children may change.
- Aliases, referrals, caches, directory sync, and integrated systems may need updating.
- Old search bases no longer contain the moved branch; new search bases must cover the destination.

For large trees, estimate the number of affected entries beforehand, inventory referencing systems, bound execution time, and prepare an appropriate rollback/recovery plan.

## 7. Do Not Arbitrarily Substitute Move with Copy + Delete

An approach that seems plausible is:

1. Read the entry at the old DN.
2. `bind` the entry again with the same attributes at the new DN.
3. `unbind` the old DN.

However, those are **two or more independent operations**, carrying different risks and semantics than Modify DN:

| Concern | Modify DN (when server-supported) | Copy + delete |
|---|---|---|
| Business semantics | Renames/relocates the same entry | Creates a new entry then deletes the old entry |
| System identity | Can preserve internal identifiers per server rules | May generate new IDs/timestamps or lose server-managed attributes |
| Unreadable attributes | Server can handle them internally | Copying from search results may miss hidden attributes |
| Partial failure | Single rename request per server capabilities | May leave both entries or lose data if ordering fails |
| Child entries | Can be moved with the branch if supported | Must copy each entry in proper order and handle relationships |
| ACLs, passwords, controls | Depends on server policy | Cannot assume intact copying |

Therefore, within **the same directory server and within supported scope**, prefer Modify DN for relocation. When moving across servers or partitions that do not support rename, build a dedicated migration workflow with data verification, permissions, identities, intermediate states, and recovery.

## 8. Impact on DN References and Authentication

An entry moved to a new parent may keep many of its attributes unchanged, but the new DN affects systems linked by DN.

### Groups with the `member` Attribute

Suppose a group has the following data:

~~~ldif
dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: developers
member: uid=linh,ou=active,dc=example,dc=org
~~~

After Linh moves to `ou=alumni`, the `member` value may still carry the **old DN**. Some servers have a *referential integrity* mechanism that updates references on rename/move, but this is not a universal guarantee across all LDAP servers.

If the server does not handle it automatically, the application must plan to update the group attribute using **Modify**, such as replacing the old `member` value with the new DN while protecting consistency if a step fails. Do not delete and recreate the group by default.

### Bind and Application Permissions

If the application binds directly using the user's DN, the next authentication will require the current DN. Considerations include:

- A flow that looks up the user's DN from a stable key before binding.
- Refreshing caches storing DNs, principals, or membership mappings.
- Checking whether ACLs on the destination branch alter read/write/bind permissions.
- Avoiding treating the old DN as an immutable identifier in tokens, databases, or links without an update mechanism.

The DN's position in the tree can also affect search bases. For instance, if searching only under `ou=active`, a user moved to `ou=alumni` will no longer be found. This **does not prove the entry was deleted**.

## 9. Common LDAP Errors When Moving

| LDAP code | Result name | What to check |
|---|---|---|
| **0** | `success` | Move accepted; continue reconciling DNs and references |
| **32** | `noSuchObject` | Source DN or target parent does not exist, or is hidden by server policy |
| **34** | `invalidDNSyntax` | Old DN, new RDN, or new parent DN has invalid syntax |
| **50** | `insufficientAccessRights` | Insufficient permissions on the entry, source/destination parents, or related ACLs |
| **53** | `unwillingToPerform` | Server rejected due to policy or product limitations |
| **64** | `namingViolation` | Violates naming/placement rules in the DIT |
| **65** | `objectClassViolation` | Schema disallows the entry's state or applicable rules |
| **68** | `entryAlreadyExists` | Target DN is already occupied |
| **71** | `affectsMultipleDSAs` | Request spans administrative boundaries of multiple DSAs |
| **80** | `other` | Other error; inspect diagnostic messages and server-side logs |

Result codes and how Spring LDAP maps them to exceptions depend on the provider, library version, and server. For instance, missing permissions are sometimes masked by servers as a "not found" style error. **Do not catch every exception and try recreating the entry at the destination**; doing so can create unintended duplicates.

### Move Failed After Timeout: What Should You Do?

After a timeout, **it is uncertain whether the Modify DN request was applied by the server**. Instead of retrying immediately:

1. Check whether the source DN still exists.
2. Check whether the destination DN exists.
3. If both appear, verify the entry identifier to detect duplicate data or another entry occupying the destination.
4. If only the destination remains, the move may have succeeded; continue reconciling attributes and references.
5. If only the source remains, evaluate the error and preconditions before resending.
6. If neither is found, check ACLs, search bases, replication delay, and server logs; do not immediately conclude the entry was lost.

In replicated systems, the state visible across different replicas may not synchronize instantaneously. Identify the primary source server or an appropriate consistency mechanism when inspecting after an incident.

## 10. Designing a Safe Move API in Applications

A dangerous API is:

~~~java
public void move(String oldDn, String newDn) {
    ldapTemplate.rename(
            LdapNameBuilder.newInstance(oldDn).build(),
            LdapNameBuilder.newInstance(newDn).build()
    );
}
~~~

If exposed directly over HTTP without restricting permissions and locations, users could request moving entries to out-of-scope branches. Valid DN parsing alone **is not enough** to authorize the operation.

A safer design is to **allow transitions between fixed branches**, accepting only a valid user key from an already-authorized calling layer:

~~~java
public void archiveEmployee(String uid) {
    // After the service has verified permissions and business state.
    Name oldDn = LdapNameBuilder.newInstance()
            .add("ou", "active")
            .add("uid", uid)
            .build();

    Name newDn = LdapNameBuilder.newInstance()
            .add("ou", "alumni")
            .add("uid", uid)
            .build();

    ldapTemplate.rename(oldDn, newDn);
}
~~~

The second example narrows the operation's scope by API design. For production readiness, add business authorization checks, entry/parent validation, state policies, auditing, race-condition handling, and downstream data controls.

If dynamic parents must be accepted, parse each DN with a dedicated DN API like `LdapName`, determine ancestor relationships accurately by RDN, and compare against an explicit **branch allowlist**. Simple string suffix checks can miss escaping or misinterpret equivalent DN representations.

### Pre- and Post-Move Checklist

| Stage | What to verify |
|---|---|
| **Before** | Source DN and target parent exist; target identifier is accurate; new DN has no entry; schema and ACLs are valid |
| **Before** | Move is within permitted scope; impact of DN change on groups, caches, service accounts, and replicas is assessed |
| **During** | Connection has TLS properly configured; passwords are not logged; track results per request |
| **After** | New DN is accessible; old DN is no longer at original location; core identifiers/attributes remain intact |
| **After** | Group references and related systems are updated; audit logs record old DN, new DN, and outcome at an appropriate data level |

Never include passwords, bind credentials, or sensitive attributes in logs. DNs can also contain personal data and must follow the application's logging and retention policies.

## 11. Testing Moves with Spring LDAP

For this lesson, integration tests against an isolated LDAP server reflect move capabilities and ACLs far more accurately than a mock that only verifies `rename(...)` was invoked.

Recommended scenarios:

1. **Successful leaf entry move**: create two parents and a user entry, move from `ou=active` to `ou=alumni`, verify the old DN is gone and the new DN has the corresponding entry.
2. **Preserve RDN**: compare `uid` and basic attributes before/after to ensure the identifier was not accidentally altered when only changing parents.
3. **Destination already exists**: pre-create an entry at the target DN, verify the operation is rejected and the original entry remains intact.
4. **New parent does not exist**: confirm the error and ensure the application does not unexpectedly auto-create the parent.
5. **Insufficient permissions**: test with an account having only read access or lacking cross-branch move permissions.
6. **Move a branch with children**: on a server that supports it, verify all child DNs update properly and related data is not lost.
7. **Cross naming context**: test product-specific behavior; do not assume moving across two partitions succeeds.
8. **RDN input with special characters**: such as a UID containing commas or characters requiring escaping under naming policy; verify the DN builder constructs a valid name when schema permits.
9. **Timeout/retry**: simulate connection loss after sending the request; verify the code re-checks state instead of automatically copying or deleting.
10. **References and search bases**: verify search modules, groups, and caches using the DN after the move.

### Practice Exercise

Given the initial tree:

~~~text
dc=example,dc=org
├── ou=employees
│   ├── uid=mai
│   └── uid=nam
└── ou=former
~~~

Requirements:

1. Write the old DN and new DN if moving `uid=mai` to `ou=former` while keeping the UID.
2. Identify the corresponding `entry`, `newrdn`, and `newSuperior` of Modify DN.
3. Write a Java example calling `LdapTemplate.rename(...)` with relative DNs.
4. If a group has `member: uid=mai,ou=employees,dc=example,dc=org`, what must the application check after the move?
5. If `uid=mai,ou=former,dc=example,dc=org` already exists, what error may occur?
6. Why should you not replace this with a new bind followed by an old unbind?

**Solution Hints:**

- Old DN: `uid=mai,ou=employees,dc=example,dc=org`. New DN: `uid=mai,ou=former,dc=example,dc=org`.
- `entry` is the old DN; `newrdn` remains `uid=mai`; `newSuperior` is `ou=former,dc=example,dc=org`.
- In Spring LDAP with base `dc=example,dc=org`:

~~~java
Name oldDn = LdapNameBuilder.newInstance()
        .add("ou", "employees")
        .add("uid", "mai")
        .build();

Name newDn = LdapNameBuilder.newInstance()
        .add("ou", "former")
        .add("uid", "mai")
        .build();

ldapTemplate.rename(oldDn, newDn);
~~~

- Check whether `member` is automatically updated to the new DN by the server; if not, design a Modify operation on the group.
- An already-occupied destination DN can trigger `entryAlreadyExists (68)`.
- Copy + delete can alter system identity, lose special attributes, and leave inconsistent intermediate states if a step fails.

## 12. Self-Check Questions

**1. Does moving an entry to a new parent DN require changing `uid`?**

No. If the RDN remains `uid=linh`, only the parent DN changes; the new full DN still differs from the old DN.

**2. Does `newSuperior` belong to the entry's schema attributes or to the Modify DN operation?**

It belongs to the Modify DN request. It specifies the new parent; it is not a default attribute of the entry.

**3. Can `LdapTemplate.unbind(...)` followed by `bind(...)` be used to simulate a move equivalently?**

They should not be considered equivalent. Those are separate create/delete operations with different risks regarding identity, server-managed attributes, and partial failures.

**4. Is moving a parent entry with children guaranteed to be supported on every LDAP server?**

No. Behavior with subtrees, partitions, ACLs, and naming contexts depends on the server. When supported, child entry DNs update along with the parent DN.

**5. Does a successful move automatically update all `member` attributes across the entire directory?**

There is no universal guarantee. You must verify the actual referential integrity mechanism.

**6. Why do applications need to care about DN caches after a move?**

Because the new DN is used for lookups, binds, or references; caches holding the old DN can cause lookups in the wrong location, login failures, or broken links.

## References

- [RFC 4511 — Lightweight Directory Access Protocol (LDAP): The Protocol](https://www.rfc-editor.org/rfc/rfc4511): structure of Modify DN, `newrdn`, `deleteoldrdn`, and `newSuperior`.
- [RFC 4512 — LDAP: Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512): DNs, DIT, entries, and data models.
- [RFC 4514 — LDAP: String Representation of Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514): DN syntax and escaping.
- [Spring LDAP Reference](https://docs.spring.io/spring-ldap/reference/): `ContextSource`, `LdapTemplate`, and directory write operations.
- [Spring LDAP API — LdapTemplate](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/LdapTemplate.html): reference for `rename(...)` signatures by version.
- [Java SE JNDI Context](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/Context.html): `rename(...)` API for JNDI operations.

## Key Takeaways

**Moving an entry to another parent DN is a DN-changing operation**, typically executed via LDAP Modify DN: **`entry`** is the old DN, **`newrdn`** is the relative name at the new location, and **`newSuperior`** specifies the target parent DN. In Spring LDAP, you can call `LdapTemplate.rename(oldDn, newDn)` with DNs relative to the `ContextSource` base. Ensure the target parent exists, the new DN is unoccupied, schema and ACLs permit the action, and the move scope is supported by the server. After moving, **verify child DNs, groups with DN references, caches, permissions, and authentication flows** so the entire application continues functioning correctly.
