# Distinguishing Rename from Attribute Update in Spring LDAP

An LDAP entry has a **DN** (*Distinguished Name*) to identify its position in the tree and **attributes** to store data. When asked to "rename a user," an application might be referring to three different things: changing a display attribute such as `displayName`, changing the entry's **RDN** from `uid=lan` to `uid=lan.tran`, or moving the entry to another branch. Choosing the wrong operation can leave the application still looking up the user at the old DN, trigger schema constraint errors, or break references to the entry.

In **Spring LDAP**, `LdapTemplate.modifyAttributes(...)` handles attribute changes, while `LdapTemplate.rename(...)` changes the entry's identifying name. These two groups of operations correspond to two different LDAP protocol operations: **Modify** and **Modify DN**. This lesson helps you determine precisely when to use each group, how to combine them, and how to verify the results.

After this lesson, you will be able to:

- Distinguish DN/RDN, data attributes, and naming attributes.
- Identify when a requirement calls for LDAP **Modify** or **Modify DN**.
- Explain the impact of `newRDN`, `deleteOldRDN`, and `newSuperior` on rename/move operations.
- Implement examples using `LdapTemplate.lookupContext(...)`, `modifyAttributes(...)`, and `rename(...)` with relative DNs.
- Diagnose schema errors, DN conflicts, permissions, concurrent modifications, and DN references after moving entries.

## 1. DN Identifies the Entry; Attributes Describe the Entry

Suppose LDAP contains the following entry:

```ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Lan Nguyen
sn: Nguyen
displayName: Lan Nguyen
mail: lan@example.org
```

Here:

- **The DN** is `uid=lan,ou=people,dc=example,dc=org`, locating the entry in the LDAP tree.
- **The RDN** of the entry is `uid=lan`, the naming component relative to the parent entry `ou=people,dc=example,dc=org`.
- `uid` is the **attribute used in the RDN**; the value `lan` must match the entry's identifier.
- `cn`, `sn`, `displayName`, and `mail` describe the entry's information; they may be modified without changing the DN, depending on schema and permissions.
- The `ou=people` branch is itself a separate entry. Moving the entry's position to `ou=alumni` changes the **DN**, even when `uid` stays unchanged.

Notably, **there is no universal rule that `uid` is always the naming attribute**. An entry might have a DN starting with `cn=...` or another RDN depending on schema design. The same `cn` attribute may be plain data on one entry while participating in the RDN of another entry.

## 2. Looking at the Outcome: How Do Update, Rename, and Move Differ?

Keep the initial entry unchanged and consider three **independent** operations:

**A. Update display attribute**

```text
BEFORE:
DN:          uid=lan,ou=people,dc=example,dc=org
displayName: Lan Nguyen

AFTER:
DN:          uid=lan,ou=people,dc=example,dc=org  (unchanged)
displayName: Lan Tran                           (changed)
```

This is an **LDAP Modify** on the `displayName` attribute. The application still looks up the entry at the old DN.

**B. Rename RDN (rename entry)**

```text
BEFORE:
DN: uid=lan,ou=people,dc=example,dc=org

AFTER:
DN: uid=lan.tran,ou=people,dc=example,dc=org
```

This is an **LDAP Modify DN**. The RDN changes from `uid=lan` to `uid=lan.tran`, so the full DN changes. The `uid` attribute can be updated as part of the operation; keeping or deleting the old RDN value relates to the `deleteOldRDN` flag (see section 4).

**C. Move entry (change parent branch)**

```text
BEFORE:
DN: uid=lan,ou=people,dc=example,dc=org

AFTER:
DN: uid=lan,ou=alumni,dc=example,dc=org
```

This is also an **LDAP Modify DN** in the sense of moving the entry to a new parent, if supported by the server. The `uid=lan` RDN stays the same, yet **the full DN changes**.

| Requirement | Does DN change? | LDAP Operation | Typical Spring LDAP API |
| --- | --- | --- | --- |
| Change `displayName` from "Lan Nguyen" to "Lan Tran" | No | Modify | `lookupContext` + `modifyAttributes` |
| Change `mail` | No | Modify | `modifyAttributes` |
| Change `cn` when the DN uses `uid` as its RDN | No, if `cn` is not part of the RDN | Modify | `modifyAttributes` |
| Change `uid=lan` in the RDN to `uid=lan.tran` | Yes | Modify DN (rename) | `rename(oldDn, newDn)` |
| Move `uid=lan` from `ou=people` to `ou=alumni` | Yes | Modify DN (move) | `rename(oldDn, newDn)`, depending on server support |
| Change both RDN and parent | Yes | Modify DN with new RDN and superior | `rename(oldDn, newDn)` if server/provider supports |
| Change data attributes **and** DN | Yes | May require both Modify and Modify DN | Two explicitly designed/verified operations |

**Rule of thumb for choosing an operation:** If the goal is to change **how the entry is located in the tree**, think `rename`. If the goal is to change **the entry's data** while keeping its identifier, think `modifyAttributes`.

## 3. LDAP Modify Changes Attribute Values

An LDAP **ModifyRequest** targets an existing DN and sends a list of attribute modifications. The basic modification operations are:

| Modification | Meaning | Example |
| --- | --- | --- |
| ADD | Add a value/attribute | Add another `telephoneNumber` if schema allows |
| REPLACE | Replace existing values | Set `displayName` to "Lan Tran" |
| DELETE | Remove a value or attribute | Remove `description` if optional |

With Spring LDAP, a convenient approach is to retrieve the entry's context, modify attributes, and call `modifyAttributes`:

```java
import javax.naming.Name;

import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public final class ProfileService {
    private final LdapTemplate ldapTemplate;

    public ProfileService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void updateDisplayName(String uid, String displayName) {
        // ContextSource assumes base dc=example,dc=org.
        Name dn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();

        DirContextOperations entry = ldapTemplate.lookupContext(dn);

        // Only changes data, does not change DN.
        entry.setAttributeValue("displayName", displayName);

        ldapTemplate.modifyAttributes(entry);
    }
}
```

If calling:

```java
service.updateDisplayName("lan", "Lan Tran");
```

the DN remains `uid=lan,ou=people,dc=example,dc=org`. The server may reject the modification due to ACL permissions, syntax constraints, or schema rules; valid Java execution does not mean the LDAP operation is guaranteed to succeed.

### Modifying Multiple Attributes in One Modify Call

`DirContextOperations`/`DirContextAdapter` in Spring LDAP tracks modified attributes, allowing multiple changes to be sent in a single `modifyAttributes` call:

```java
Name dn = LdapNameBuilder.newInstance("ou=people")
        .add("uid", "lan")
        .build();

DirContextOperations entry = ldapTemplate.lookupContext(dn);
entry.setAttributeValue("displayName", "Lan Tran");
entry.setAttributeValue("mail", "lan.tran@example.org");

ldapTemplate.modifyAttributes(entry);
```

In LDAP, a single **ModifyRequest** containing multiple attribute changes on **the same entry** is processed by the server as one protocol-level unit—either succeeding or returning an error. That **does not** turn separate Modify and Modify DN calls into a single overarching transaction.

### Limitations When an Attribute Participates in the RDN

If an entry has DN `cn=Lan Nguyen,ou=people,dc=example,dc=org`, the `cn=Lan Nguyen` value is part of the **RDN**. Attempting to replace the entire `cn` with `Lan Tran` via Modify may be rejected by the server because it deletes the value currently used for naming while the DN still contains `cn=Lan Nguyen`.

For the requirement "change `cn` in the DN," you must consider **Modify DN**. After renaming, you may also need to adjust other related attributes such as `displayName` and application references.

Do not apply `REPLACE_ATTRIBUTE` to an attribute belonging to the RDN without verifying the exact naming rules and server behavior.

## 4. LDAP Modify DN: Renaming Can Also Change the RDN Attribute

In the LDAP protocol, **Modify DN** (*modDN*) includes the following core parameters:

- **entry**: the old DN of the entry to rename.
- **newRDN**: the new RDN, e.g., `uid=lan.tran`.
- **deleteOldRDN**: whether to delete the attribute value constituting the old RDN.
- **newSuperior**: the new parent DN when moving the entry to another branch, if supported and permitted.

Logical illustration:

```text
Modify DN
  entry:        uid=lan,ou=people,dc=example,dc=org
  newRDN:       uid=lan.tran
  deleteOldRDN: true
  newSuperior:  (unchanged, still ou=people,dc=example,dc=org)
```

Expected result when the server accepts:

```ldif
dn: uid=lan.tran,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan.tran
cn: Lan Nguyen
sn: Nguyen
displayName: Lan Nguyen
mail: lan@example.org
```

Key takeaway: Rename **does not necessarily change profile attributes** `cn`, `displayName`, or `mail`. It renames the entry; the server handles attribute values participating in the RDN according to Modify DN rules.

### How Does `deleteOldRDN` Affect the Entry?

Suppose the old RDN is `uid=lan` and the new RDN is `uid=lan.tran`. With a schema allowing multiple `uid` values:

| `deleteOldRDN` value | `uid` value after rename in a typical scenario |
| --- | --- |
| `true` | Old RDN value `lan` is removed if no longer needed for the new name; `uid=lan.tran` exists |
| `false` | Old value `lan` is retained alongside new value `lan.tran`, if schema/server rules allow |

Do not assume `deleteOldRDN=false` always succeeds. For single-valued attributes (*SINGLE-VALUE*), holding both old and new values simultaneously can violate the schema; ACLs, naming constraints, or server policies can also block the rename.

**Do not assume `LdapTemplate.rename(...)` lets you pass `deleteOldRDN` as a method argument.** The template API expresses a rename between two DNs; to control detailed provider behavior, check the JNDI/LDAP mechanisms and configurations supported by your Spring LDAP version or directory server. When relying on retaining the old value, **re-read the entry** after renaming and inspect the actual attributes.

### An RDN Can Consist of Multiple Attribute-Value Pairs

For example:

```text
cn=Lan Nguyen+uid=lan,ou=people,dc=example,dc=org
```

The entire `cn=Lan Nguyen+uid=lan` is **one multi-valued RDN**. Changing it to `cn=Lan Tran+uid=lan` can affect the `cn` value participating in the RDN. You cannot assume that updating an attribute in Java automatically updates the DN along with it.

When constructing DNs in Java, use `LdapName`/`Rdn` or `LdapNameBuilder` so characters like commas, plus signs, backslashes, and spaces inside values are not mishandled.

## 5. Renaming with `LdapTemplate.rename(...)`

Spring LDAP provides `LdapTemplate.rename(Name oldDn, Name newDn)`. Example:

```java
import javax.naming.Name;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public final class AccountNamingService {
    private final LdapTemplate ldapTemplate;

    public AccountNamingService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void renameUid(String oldUid, String newUid) {
        // Both DNs are relative to dc=example,dc=org.
        Name oldDn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", oldUid)
                .build();

        Name newDn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", newUid)
                .build();

        ldapTemplate.rename(oldDn, newDn);
    }
}
```

Example invocation:

```java
AccountNamingService service = new AccountNamingService(ldapTemplate);
service.renameUid("lan", "lan.tran");
```

Assuming the entry exists, the new DN is unoccupied, and permissions and schema allow it, the result is an identity transition:

```text
uid=lan,ou=people,dc=example,dc=org
    ↓ LdapTemplate.rename(...)
uid=lan.tran,ou=people,dc=example,dc=org
```

After a successful rename:

- Looking up by **the old DN** typically no longer finds that entry, unless the server has a dedicated alias/forwarding mechanism.
- **The new DN** is the address to access the entry; update every place the application stores DNs if using the DN as a key.
- Non-RDN attributes are generally preserved; RDN attributes may be adjusted according to `deleteOldRDN` and server rules.
- Rename does not create a new entry or duplicate data; it changes the identifier of the existing entry.
- Do not assume every server allows renaming/moving entries that have children or across all naming contexts.

### `ContextSource` Base DN

If `LdapContextSource` is configured with:

```text
url:     ldaps://ldap.example.org:636
base DN: dc=example,dc=org
```

then the two names passed to `rename(...)` should be **relative DNs**:

```text
oldDn = uid=lan,ou=people
newDn = uid=lan.tran,ou=people
```

Do not repeat `dc=example,dc=org` in both names when Spring LDAP already applies the base. Before running against a real system, verify how the APIs in use handle base DNs and naming contexts.

## 6. Moving with `rename`: Changing Parent Without Necessarily Changing RDN

In Spring LDAP, a `rename(oldDn, newDn)` call can also represent moving an entry if `newDn` belongs to a different parent branch and the server/provider supports the operation:

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

// ContextSource base: dc=example,dc=org.
Name oldDn = LdapNameBuilder.newInstance("ou=people")
        .add("uid", "lan")
        .build();

Name newDn = LdapNameBuilder.newInstance("ou=alumni")
        .add("uid", "lan")
        .build();

// Only run when target entry does not exist, parent branch exists,
// and ACLs and server allow moving between the two OUs.
// ldapTemplate.rename(oldDn, newDn);
```

When the move succeeds:

```text
Before: uid=lan,ou=people,dc=example,dc=org
After:  uid=lan,ou=alumni,dc=example,dc=org
```

`uid` does not change, yet **the full DN changes**. If the entry has children, the DNs of child entries may also be affected when moving the entire subtree, depending on server mechanisms and support. That is one reason impact analysis is needed before moving a container.

### LDAP Server Support Boundaries

A server may enforce restrictions such as:

- Disallowing moves across another naming context or between two directory servers.
- Requiring delete/move permissions at the old parent and create/naming permissions at the new parent.
- Disallowing moving certain structural object classes into invalid locations.
- Rejecting moves when the entry has children, belongs to a protected object, or violates custom policies.
- Using controls, extended operations, or special behavior for certain entry types.

Therefore, **being able to rename an RDN within the same OU does not prove the server supports moving between two OUs**. Test against the actual directory server and inspect the LDAP result code if it fails.

## 7. Combining Rename with Attribute Updates When Business Logic Requires Both

A requirement might need both operations. For example, "User changes display name to Lan Tran and changes account from `uid=lan` to `uid=lan.tran`" consists of:

1. **Modify DN** to change the entry's identifier.
2. **Modify** to update `displayName` and/or `mail` per business rules.

Workflow description:

```mermaid
flowchart TD
    A[Receive rename request] --> B{Change RDN or parent DN?}
    B -- No --> C[Only Modify changed attributes]
    B -- Yes --> D[Determine oldDn and newDn]
    D --> E[Validate new DN, schema, and permissions]
    E --> F[Modify DN: rename or move]
    F --> G{Profile attributes to change?}
    G -- Yes --> H[Modify attributes at new DN]
    G -- No --> I[Re-read new DN]
    H --> I
    C --> J[Re-read current DN]
    I --> K[Check references and results]
    J --> K
```

### Example Separating Both Intents

```java
import javax.naming.Name;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.support.LdapNameBuilder;

// ContextSource has base dc=example,dc=org.
Name oldDn = LdapNameBuilder.newInstance("ou=people")
        .add("uid", "lan")
        .build();

Name newDn = LdapNameBuilder.newInstance("ou=people")
        .add("uid", "lan.tran")
        .build();

// 1. Change entry identifier.
ldapTemplate.rename(oldDn, newDn);

// 2. Update attributes at the NEW DN.
DirContextOperations entry = ldapTemplate.lookupContext(newDn);
entry.setAttributeValue("displayName", "Lan Tran");
entry.setAttributeValue("mail", "lan.tran@example.org");
ldapTemplate.modifyAttributes(entry);
```

**Consistency warning:** These are **two separate LDAP operations**. If rename succeeds while attribute modification fails, the entry may already sit at the new DN with old display data. Do not assume automatic synchronous rollback across the sequence.

A sound implementation strategy is to validate data and permissions first, record old/new DNs, execute changes within a workflow with error handling, and **re-read the new DN to verify the result**. When strict consistency is required, evaluate server-specific transaction/control features or design conditional compensation; do not rely on database `@Transactional` to roll back LDAP automatically.

### When to Update First vs. Rename First?

If only changing `displayName` without changing the DN, modifying the attribute suffices. If an attribute participates in the RDN, modifying it directly may violate naming constraints; usually you must rename first and then adjust profile attributes at the new DN. Exact ordering depends on schema, ACLs, and business rules. There is no single fixed sequence guaranteed to work on every server.

## 8. Verifying Results Before and After the Operation

A system should distinguish **request success** from **actual post-request state**. Using the `uid=lan` → `uid=lan.tran` rename example:

| What to verify | Reason |
| --- | --- |
| New DN is readable via `lookup`/`lookupContext` | Confirm the entry now exists at the new location |
| Whether old DN still exists | Detect aliases, forwarding, or naming failures |
| Attribute values participating in the RDN | Understand server behavior for keeping/removing old values |
| `cn`, `displayName`, `mail` after rename | Ensure required business values are accurate |
| Groups, reference attributes, or systems using the old DN | Identify references needing updates |
| Authentication/search flows using the new DN | Avoid accidentally locking accounts in dependent flows |

An example reading attributes back:

```java
import javax.naming.Name;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.support.LdapNameBuilder;

Name newDn = LdapNameBuilder.newInstance("ou=people")
        .add("uid", "lan.tran")
        .build();

DirContextOperations verified = ldapTemplate.lookupContext(newDn);

System.out.println(verified.getStringAttribute("displayName"));
System.out.println(verified.getStringAttributes("uid"));
```

`getStringAttributes("uid")` returns multiple values if present; do not assume rename always removes the old uid value. When an operation can fail partway through, record progress state and provide safe read-verification logic before retrying.

### Are DN References Automatically Updated?

There is no universal guarantee that **every** attribute containing a DN or every external application will automatically update on rename/move. Some directory servers provide *referential integrity* features for certain attributes like group memberships; other servers do not support it or update only conditionally.

If an application stores `uid=lan,ou=people,dc=example,dc=org` as a long-term identifier, renaming breaks the assumption that DNs are immutable. For systems needing stable identifiers, consider a dedicated internal ID or an immutable identifier attribute provided by **the specific directory server** (e.g., `entryUUID` on some LDAP servers, `objectGUID` in Active Directory). These attributes vary across servers, may be operational attributes, and must be accessed with appropriate ACLs.

## 9. Common Errors

| Scenario | Possible cause | How to handle |
| --- | --- | --- |
| Changed `displayName` but app still finds at old DN | Modify does not change DN; this is expected behavior | Only use rename if actually changing RDN or parent |
| Set `uid=lan.tran` via Modify yet DN stays `uid=lan` | Modify attribute does not perform Modify DN; server may reject changing RDN value | Use `rename` when changing RDN is required |
| Rename reports `entryAlreadyExists` (68) | Target DN is already in use | Inspect target DN and handle conflict; do not overwrite |
| Rename reports `noSuchObject` (32) | Old DN or required parent does not exist | Check relative/base DN, parent branch, and concurrent changes |
| Rename reports `insufficientAccessRights` (50) | Lacks permission to rename/move entry | Check ACLs on the entry and relevant parent locations |
| Rename reports `namingViolation` (64), `objectClassViolation` (65), or `constraintViolation` (19) | Invalid new name, schema, or attribute values | Check RDN, object class, attribute types, and naming rules |
| Move fails even though same-OU rename works | Server disallows branch moves or naming context/ACL mismatch | Check permissions, Modify DN support with newSuperior, server boundaries |
| Rename succeeds but groups or caches still use old DN | DN references are not automatically updated everywhere | Check referential integrity mechanism, update required reference sources |
| Two requests from clients write concurrently | DN or values were already altered by another client | Re-check state, handle conflict, and avoid unbounded retries |
| After rename, `uid` has both old and new values | Old RDN value kept or schema permits multi-value | Check `deleteOldRDN` and provider/server policies |

In Spring LDAP, JNDI exceptions from the directory server are typically translated into Spring LDAP exceptions. For diagnostics, retain operation details, DNs, LDAP result codes, and root causes in logs with appropriate access controls; do not log passwords or unnecessary sensitive data.

## 10. Practice: Same Entry, Three Business Requirements

Suppose the necessary entries and OUs exist in a **test LDAP environment**:

```text
dc=example,dc=org
├── ou=people
│   └── uid=lan
└── ou=alumni
```

The connection account has appropriate permissions; `ContextSource` uses LDAPS/StartTLS with certificate verification and base `dc=example,dc=org`.

**Exercise A – Change Display Name:**

From `displayName: Lan Nguyen` to `displayName: Lan Tran`, keeping `uid=lan`. Call `lookupContext`, modify `displayName`, use `modifyAttributes`, and verify the DN remains under `ou=people`.

**Exercise B – Change UID in RDN:**

From `uid=lan,ou=people` to `uid=lan.tran,ou=people`. Use `LdapNameBuilder` to construct two relative DNs and call `rename`. Then read the entry at the new DN, inspect the `uid` attribute, and verify the application no longer relies on the old DN.

**Exercise C – Move OU:**

From `uid=lan.tran,ou=people` to `uid=lan.tran,ou=alumni`. Use `rename` with the new parent **if the directory server allows it**. Re-read at the new DN; check the state of systems or attributes referencing the DN.

### Self-Check Questions

**Question 1.** Does changing `mail` from `lan@example.org` to `lan.tran@example.org` require calling `rename`?

**Answer:** No, if `mail` does not participate in the RDN and the requirement does not change the entry's location/name. Use Modify to update the attribute.

**Question 2.** An entry has DN `cn=Lan Nguyen,ou=people,dc=example,dc=org`. To make the DN `cn=Lan Tran,ou=people,dc=example,dc=org`, is editing `displayName` alone sufficient?

**Answer:** No. The DN contains `cn=Lan Nguyen`, so Modify DN is needed to change the RDN; `displayName` is an independent profile attribute.

**Question 3.** Is moving entry `uid=lan,ou=people` to `uid=lan,ou=alumni` while keeping `uid` unchanged a regular attribute update?

**Answer:** No. That is a move, which changes the full DN and requires Modify DN/`newSuperior` when supported by the server.

**Question 4.** If `rename` succeeds and then `modifyAttributes` throws an error, do the two operations automatically roll back?

**Answer:** Never assume that. Those are two separate LDAP operations; rename may have already succeeded while the attribute update failed.

**Question 5.** Does `deleteOldRDN=false` guarantee keeping the old UID on every server?

**Answer:** No. The attribute may be restricted to a single value or the server may have custom rules. Check schema, provider, and actual data after the operation.

**Question 6.** Why do you need to check groups and systems referencing the DN after changing the RDN or moving OUs?

**Answer:** Rename/move changes the full DN. There is no universal guarantee that every place storing the DN string will update accordingly.

## Key Takeaways

**Modify changes an entry's data; Modify DN changes an entry's name or position in the LDAP tree.** With Spring LDAP, use `LdapTemplate.modifyAttributes(...)` when you only need to modify `cn`, `mail`, `displayName`, or other attributes that do not affect the RDN. Use `LdapTemplate.rename(...)` when changing the RDN or parent DN, while accounting for old RDN values, schema, ACLs, and DN references. When business logic requires both types of changes, organize them into explicit operations, verify state after each key step, and plan for partial-failure handling.
