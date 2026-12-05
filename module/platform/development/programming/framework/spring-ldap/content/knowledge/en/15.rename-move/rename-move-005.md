# Changing Parent and Required Permissions

## Learning Objectives

In LDAP, an entry belongs to a position in the directory tree. Moving an entry from one branch to another **changes its parent** (parent entry), which changes the entry's **Distinguished Name (DN)**. With **Spring LDAP**, the operation is typically performed using `LdapTemplate.rename(oldDn, newDn)`, backed by LDAP's **Modify DN** operation.

After this lesson, you will be able to:

- Distinguish changing the **RDN** from changing the **parent**, and recognize when both change.
- Construct valid source/destination DNs when using a `ContextSource` configured with a base DN.
- Call `LdapTemplate.rename(...)` to move an entry to a different parent.
- Explain the typical permissions required on the **moved entry**, **old parent**, and **new parent**, while recognizing that ACL mechanisms depend on the LDAP server.
- Verify pre- and post-move conditions, classify errors, and assess impacts on DN references, search scopes, inherited permissions, and business data.

This lesson belongs to the **Rename and Move** chapter of Spring LDAP. The principles covering DNs, schema, access permissions, and secure connections also apply when working via JNDI, `LdapClient`, or the ODM layer.

## 1. What Is Changing the Parent?

Suppose the directory has base DN `dc=example,dc=org`:

~~~text
dc=example,dc=org
├── ou=engineering
│   └── uid=lan
└── ou=support
~~~

Lan's entry has the full DN:

~~~text
uid=lan,ou=engineering,dc=example,dc=org
~~~

When moving Lan to the `ou=support` branch, the DN becomes:

~~~text
uid=lan,ou=support,dc=example,dc=org
~~~

The `uid=lan` part is the **Relative Distinguished Name (RDN)**, while `ou=engineering,dc=example,dc=org` is the path to the **parent**. In this example, the RDN remains `uid=lan`; only the parent changes.

Before and after:

~~~text
BEFORE                                 AFTER
dc=example,dc=org                     dc=example,dc=org
├── ou=engineering                    ├── ou=engineering
│   └── uid=lan                        └── ou=support
└── ou=support                             └── uid=lan
~~~

Distinguishing three operations:

| Operation | Old DN | New DN | What changes |
| --- | --- | --- | --- |
| Change RDN, keep parent | `uid=lan,ou=engineering,...` | `uid=lan.nguyen,ou=engineering,...` | The entry's relative name |
| Change parent, keep RDN | `uid=lan,ou=engineering,...` | `uid=lan,ou=support,...` | The entry's position in the tree |
| Change RDN and parent | `uid=lan,ou=engineering,...` | `uid=lan.nguyen,ou=support,...` | Both relative name and position |

All three belong to LDAP's **Modify DN** operation group. This is not how you individually change `department`, `description`, or `mail` attributes. Those attributes can be modified with `modifyAttributes(...)`, but editing attributes alone does not move the entry to a different OU.

> **Key point:** The parent in a DN represents the structural location of the entry. Changing `ou=engineering` to `ou=support` in the DN **does not automatically** set a business attribute `department=support`, nor does it automatically update every place storing the old DN string.

## 2. LDAP Modify DN Mechanism When Changing Parent

LDAP defines the **Modify DN** operation (RFC 4511, Section 4.9). At the protocol level, a request contains these key parameters:

- **entry**: the current DN of the entry to rename/move.
- **newRDN**: the new RDN (which may be identical to the old RDN when only changing parents).
- **deleteOldRDN**: whether to remove old RDN values from related attributes when the RDN changes.
- **newSuperior**: the DN of the new parent, used when moving the entry to another branch.

For Lan's move example, conceptualize the request as:

~~~text
entry:        uid=lan,ou=engineering,dc=example,dc=org
newRDN:       uid=lan
newSuperior:  ou=support,dc=example,dc=org
~~~

The server validates the target DN, new parent, schema, and LDAP account permissions before executing. If successful, queries for the old DN typically no longer find the entry, while the new DN becomes accessible.

Spring LDAP provides a convenient call using **source DN** and **destination DN**:

~~~java
ldapTemplate.rename(oldDn, newDn);
~~~

The library handles JNDI/LDAP interactions; the developer must construct both DNs properly and handle errors according to context.

### What Modify DN Does Not Guarantee

1. **Does not create the new parent:** `ou=support` must already exist before moving an entry into it.
2. **Does not automatically sync external data:** other databases, application configurations, or DN references may still retain the old DN.
3. **Does not alter business attributes:** moving to a new OU does not equate to editing `department` or changing permission groups.
4. **Does not necessarily support every directory tree:** the server may restrict moving entries with children, moving across naming contexts, or moving across servers.
5. **Is not a cross-service transaction:** Modify DN has its own semantics in LDAP, and updating other systems afterward must be coordinated separately.

## 3. Spring LDAP Example with `LdapTemplate.rename(...)`

Suppose the application configures `LdapTemplate` from a `ContextSource`, where:

~~~text
base DN: dc=example,dc=org
~~~

In that case, DNs passed to `LdapTemplate` are typically **relative to the base**:

~~~text
oldDn = uid=lan,ou=engineering
newDn = uid=lan,ou=support
~~~

Example of a service moving an entry:

~~~java
import javax.naming.Name;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Service;

@Service
public class EmployeeMoveService {

    private final LdapTemplate ldapTemplate;

    public EmployeeMoveService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void moveLanToSupport() {
        Name oldDn = LdapNameBuilder.newInstance()
            .add("ou", "engineering")
            .add("uid", "lan")
            .build();

        Name newDn = LdapNameBuilder.newInstance()
            .add("ou", "support")
            .add("uid", "lan")
            .build();

        ldapTemplate.rename(oldDn, newDn);
    }
}
~~~

The line `ldapTemplate.rename(oldDn, newDn)` requests the LDAP server to move the `uid=lan` entry to `ou=support`. Both OUs must exist, the connection account must have appropriate permissions, and the new DN must not collide with an existing entry.

**Why use `LdapNameBuilder`?** A DN is a structured value with escaping rules and RDN ordering. Concatenating strings like `"uid=" + uid + ",ou=" + ou` is error-prone if values contain commas, plus signs, or special characters. The DN builder constructs name components with explicit structure.

### 3.1. Do Not Duplicate the Base DN

If `ContextSource` already has base `dc=example,dc=org`, the example above uses:

~~~text
uid=lan,ou=engineering
uid=lan,ou=support
~~~

Do not append `dc=example,dc=org` to these relative DNs and pass them as if no base were configured; the operation could target the wrong branch. If the application configures `ContextSource` without a base, the input DN convention differs and must match the actual context configuration.

### 3.2. Changing Parent with Dynamic Parameters

When building a "move employee to another department" feature, restrict source and target OUs to approved business branches. Example using an enum:

~~~java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

public enum PersonUnit {
    ENGINEERING("engineering"),
    SUPPORT("support");

    private final String ou;

    PersonUnit(String ou) {
        this.ou = ou;
    }

    public String ou() {
        return ou;
    }
}

// Inside EmployeeMoveService:
private Name personDn(String uid, PersonUnit unit) {
    return LdapNameBuilder.newInstance()
        .add("ou", unit.ou())
        .add("uid", uid)
        .build();
}

public void movePerson(String uid, PersonUnit from, PersonUnit to) {
    if (from == to) {
        throw new IllegalArgumentException("Source and destination parents are the same");
    }

    // Validate uid per business rules before calling.
    Name oldDn = personDn(uid, from);
    Name newDn = personDn(uid, to);
    ldapTemplate.rename(oldDn, newDn);
}
~~~

This is an illustrative pattern; in a real application, place the code in an appropriate class with proper imports. Using an enum does not replace **LDAP server-side ACLs**: even if the application only allows selecting two OUs, the server must still authenticate and enforce write permissions.

## 4. What Permissions Are Required When Changing Parents?

This is one of the most common failure points. Moving an entry simultaneously affects **the existing entry**, **the old parent branch**, and **the new parent branch**. Therefore, a bind account that only has permission to write attributes on the entry may not have sufficient permission to move it.

Conceptual permission model:

~~~text
ou=engineering                  ou=support
   │                                │
   ├─ allow removing a child         ├─ allow adding a new child
   │                                │
   └─ uid=lan                        └─ uid=lan (after move)
      └─ allow renaming the entry's DN
~~~

| Target | Permission need | Why |
| --- | --- | --- |
| Source entry `uid=lan,ou=engineering,...` | Rename/move entry permission (Modify DN or equivalent) | Server must permit altering the entry's positional identity |
| Old parent `ou=engineering,...` | Permission to remove a child entry from the container | The entry leaves the old parent's child list |
| New parent `ou=support,...` | Permission to create/add a child entry to the container | The entry becomes a child of the new parent |
| Required lookup data | Read or lookup permissions as required by server policy | Helps locate the entry and verify before/after if required by the server |
| Involved branches and naming context | Allowed to move within supported scope | Some servers block moves across administrative boundaries or servers |

### 4.1. Permission Example in OpenLDAP

In OpenLDAP, ACL documentation describes permissions for Modify RDN/Move operations using **pseudo-attributes**:

- `write` permission on the `entry` pseudo-attribute of the entry changing its DN.
- `write` permission on the `children` pseudo-attribute of the **old parent**.
- `write` permission on the `children` pseudo-attribute of the **new parent**.

Thus, granting `write` permission on an employee's `mail` or `telephoneNumber` attribute **does not mean** having sufficient Modify DN permissions. Even if the entry belongs to the employee, the bind account can still be denied because it is not allowed to add a child to the destination OU.

The names `entry` and `children` here are **OpenLDAP-specific ACL concepts**; not every LDAP server uses these exact names or permission model. This guide describes typical conditions to help with diagnostics rather than providing an overly broad sample ACL to apply unconditionally.

### 4.2. Mental Model for Active Directory

In Active Directory, moving within the same domain typically involves **Delete Child** (or appropriate delete permission) on the source container and **Create Child** for the corresponding object type on the destination container. Exact permissions are further governed by ACLs/ACEs, deny permissions, object types, OU structure, and administrative policies.

The takeaway is to **check both parents**. An account permitted to update users in the source OU may lack permission to place users into the destination OU. When changing parents, OU-scoped policies or inherited permissions may also change; evaluate these before running in production.

### 4.3. Principle of Least Privilege

- Create a dedicated service account for move tasks, permitted only on **designated OUs**.
- Grant required permissions on the source entry and the two involved parents rather than allowing edits across the entire directory.
- Separate **attribute update**, **DN rename**, and **subtree delete** permissions based on actual need.
- Use LDAPS or StartTLS, verify server certificates, and protect credentials in `ContextSource` configuration.
- Log operations at an appropriate level (action type, result code, request ID) while avoiding logging sensitive data from DNs/attributes.
- Test ACLs with the exact intended service account; do not treat successful execution under an admin account as proof that least-privilege permissions suffice.

## 5. Conditions to Verify Before Moving

Before changing a parent, evaluate the following aspects.

### 5.1. Target Parent Must Exist and Match Schema

When `ou=support,dc=example,dc=org` does not exist, the server cannot place `uid=lan` under that branch and may return LDAP code `noSuchObject`. `rename(...)` does not auto-create OUs.

Additionally, the directory structure may enforce **DIT structure rules** or schema constraints allowing only certain entry types under certain parent types. The mere existence of the destination parent does not guarantee the move will be accepted.

### 5.2. Target DN Must Not Be in Use

If this already exists:

~~~text
uid=lan,ou=support,dc=example,dc=org
~~~

another operation attempting to move `uid=lan` to the same DN will cause a naming conflict. Never automatically overwrite or delete the target entry upon detecting a collision. If both entries belong to the same employee in business terms, follow a separate data reconciliation workflow.

### 5.3. Naming Context and Server Limits

Moving an entry between two OUs within the same naming context is generally simpler than moving across different naming contexts, domains, partitions, or LDAP servers. Some servers reject Modify DN across administrative boundaries; for example, `affectsMultipleDSAs` may be returned when a request impacts multiple DSAs.

If the business genuinely requires moving across servers or domains, do not assume `LdapTemplate.rename(...)` can do it. Check server capabilities and design a separate migration workflow if needed. "Creating a copy and deleting the original" does not share the atomic semantics of Modify DN; you must also handle schema, server-managed attributes, permissions, and failure recovery.

### 5.4. Entries with Children, Aliases, or Referrals

The lesson examples use **leaf entries** (no children) to avoid server differences. Some LDAP servers support moving an entire subtree; others reject operations on non-leaf entries or impose specific limits. Aliases, referrals, and directory boundaries can also alter processing behavior.

Do not attempt to move a large OU assuming every server permits it and every related application updates to the new DN. Check server documentation and test in an integration environment.

## 6. Handling Exceptions When Permissions or DNs Are Invalid

Spring LDAP translates common JNDI/LDAP errors into runtime exceptions in the `org.springframework.ldap` package. Avoid catching everything generically and reporting it as "employee not found."

Example of an application method classifying several key errors:

~~~java
import javax.naming.Name;

import org.springframework.ldap.NameAlreadyBoundException;
import org.springframework.ldap.NameNotFoundException;
import org.springframework.ldap.NoPermissionException;
import org.springframework.ldap.core.LdapTemplate;

// Illustrative example representing outcomes of a move operation.
public enum MoveResult {
    MOVED,
    SOURCE_OR_PARENT_NOT_FOUND,
    DESTINATION_CONFLICT,
    ACCESS_DENIED
}

public MoveResult move(Name oldDn, Name newDn, LdapTemplate ldapTemplate) {
    try {
        ldapTemplate.rename(oldDn, newDn);
        return MoveResult.MOVED;
    } catch (NameNotFoundException ex) {
        // Could be missing source entry OR target parent.
        return MoveResult.SOURCE_OR_PARENT_NOT_FOUND;
    } catch (NameAlreadyBoundException ex) {
        return MoveResult.DESTINATION_CONFLICT;
    } catch (NoPermissionException ex) {
        return MoveResult.ACCESS_DENIED;
    }
}
~~~

The example above shows a **classification strategy**; place the code in an appropriate service class in your project. Other errors such as schema violations, connection errors, referrals, or server limits still need application-layer handling. Never catch an error and return `MOVED` when the command actually failed.

| Symptom | Possible cause | Next step |
| --- | --- | --- |
| `NameNotFoundException` | Source DN or target parent does not exist; wrong base DN | Separately verify source DN, target parent, and `ContextSource` base |
| `NameAlreadyBoundException` | Target DN already holds another entry | Stop the operation; investigate naming conflict and identity rules |
| `NoPermissionException` | Missing permissions on entry, old parent, or new parent | Check ACLs along the move path using the active bind account |
| Schema/constraint violation | Entry cannot be placed under this parent type; invalid RDN/schema | Check objectClass, naming rules, and directory policies |
| Unsupported or DSA error | Move crosses naming context, server lacks subtree move support | Review server capabilities and use an appropriate migration workflow |
| TLS/connection/timeout error | Uncertain whether operation succeeded | Check infrastructure and **verify state before retrying** |

**Why avoid blind retries?** If the client loses connection after the server already moved the entry, calling `rename(oldDn, newDn)` again may report that the source DN does not exist. That result does not prove the first command failed. For critical tasks, look up both source and target DNs, compare against an immutable identifier attribute (if provided by the server), and handle uncertain states safely.

## 7. Verifying Results After Changing Parent

You can use `LdapTemplate.lookupContext(...)` to re-read the entry at the target DN and confirm the source DN is no longer found.

~~~java
import javax.naming.Name;

import org.springframework.ldap.NameNotFoundException;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;

// oldDn and newDn are Names constructed in the previous example.
ldapTemplate.rename(oldDn, newDn);

// Look up using the new DN.
DirContextOperations moved = ldapTemplate.lookupContext(newDn);
String uid = moved.getStringAttribute("uid");

// Check that the source DN no longer points to the entry.
boolean oldDnAbsent;
try {
    ldapTemplate.lookupContext(oldDn);
    oldDnAbsent = false;
} catch (NameNotFoundException ex) {
    oldDnAbsent = true;
}

// Expected: uid = "lan"; oldDnAbsent = true.
// In tests, also compare attributes that must remain preserved.
~~~

This snippet assumes the operation succeeded and no other task acted immediately afterward. In production, the two reads after the move are not in a single transaction; if concurrent updates occur, handle them at the business layer.

Do not check `uid` alone: depending on the server, an entry may be identified more reliably by a stable internal identifier (e.g., `entryUUID` on supported systems or `objectGUID` in Active Directory). Do not assume every server exposes the same identifier attribute.

### 7.1. Impact on OU-Scoped Searches

Suppose the application searches for users under `ou=engineering` with `SUBTREE_SCOPE`. After moving Lan to `ou=support`:

- Searching in the `ou=engineering` branch no longer returns Lan.
- Searching in the `ou=support` branch can return Lan.
- Searching under `dc=example,dc=org` with an appropriate scope can still find the entry.

This is a structural consequence of changing the parent, even when employee attributes remain unchanged. Business rules relying on OU locations must be re-tested.

### 7.2. DN References May Need Updating

Other applications may store DNs as keys, paths, or reference attributes. For example:

~~~text
member: uid=lan,ou=engineering,dc=example,dc=org
~~~

After a move, the value above can become a stale reference. Some servers have automatic reference-maintenance mechanisms, but **you cannot assume that for every LDAP deployment**. Identify referencing entries/applications and update mechanisms when designing an OU move.

If infrastructure applies policies by OU or inherits permissions, the account's effective privileges may differ after moving. This must be tested before/after, especially in authentication and authorization environments.

## 8. Deployment Plan and Permission Testing

A safe move plan for a Spring LDAP application typically includes:

1. **Determine canonical DNs:** compute `oldDn` and `newDn` from validated values; confirm both use the right base DN.
2. **Verify business conditions:** the user belongs to an allowed group, target parent is valid, and the operation respects naming rules.
3. **Confirm LDAP preconditions:** source entry and target parent exist, target DN does not collide, and the server supports the required move type.
4. **Verify permissions:** use the actual service account to test required permissions on the entry, source parent, and target parent; scope ACLs properly.
5. **Call `rename(...)`:** treat the server's actual response as the source of truth; prior reads do not eliminate race conditions.
6. **Verify state:** re-read the destination DN, confirm the old DN is absent, and verify attributes and related references.
7. **Record and handle incidents:** log operation outcomes without sensitive data; on uncertain errors, verify state before retrying.

Integration test matrix:

| Case | Setup | Expected outcome |
| --- | --- | --- |
| Valid move | Both OUs exist; `uid=lan` only in engineering; account has sufficient permissions | Entry exists at target DN and is gone from source DN |
| Missing target parent | `ou=support` does not exist | Move fails; OU is not auto-created |
| Target DN collision | `uid=lan,ou=support` already exists | Move rejected; old entry is not overwritten |
| Missing permission on old parent | Account cannot remove child from engineering | Move rejected; source entry unchanged |
| Missing permission on new parent | Account cannot add child to support | Move rejected; source entry unchanged |
| Missing permission on entry | Account cannot Modify DN on target entry | Move rejected even with OU permissions |
| Permission to edit `mail` but not move | Grant attribute-edit permission only | Editing `mail` may succeed, move is still rejected |
| Search scope test | Search `SUBTREE_SCOPE` at old/new OUs | Entry disappears from old OU results and appears in new OU |
| Entry with children | Test on a staging branch containing child entries | Observe behavior per LDAP server docs; never assume it always works |
| Interrupted connection | Drop connection in test environment | Application verifies source and target DNs before deciding to retry |

Permission test cases should be executed using accounts with **specific** permissions per case. Admin accounts generally have enough permissions to move entries successfully, which fails to prove that the application's least-privilege setup works properly.

## 9. Common Misconceptions

**"I updated the employee's `ou` or `department` attribute—why didn't the DN change?"** Because business attributes and the DN path are two separate data layers. Changing the parent requires a Modify DN operation, such as `LdapTemplate.rename(...)`.

**"I have write permission on the employee, so why does move still report insufficient permissions?"** Modify DN requires additional permissions involving the old and new parents. On OpenLDAP, check `children` permissions on both OUs and `entry` on the entry itself; on other servers, check the corresponding ACLs.

**"The new parent doesn't exist yet; does `rename` create it automatically?"** No. Create the parent beforehand according to schema and permissions, or choose an existing parent.

**"Can I move from one domain/LDAP server to another server?"** Not by default. Support and limits depend on the LDAP server and naming context; crossing boundaries may require a migration workflow.

**"Does changing the DN guarantee that all groups and applications update automatically?"** No. Check reference mechanisms, group memberships, and systems storing the old DN; some directories support automatic reference updates, while others do not.

**"Is checking existence first before moving safe enough?"** Not completely. Between the check and `rename(...)`, another process could delete or move the entry. You still must handle exceptions from the Modify DN operation itself.

## 10. Self-Assessment Exercises

Given the directory tree:

~~~text
dc=example,dc=org
├── ou=staff
│   └── uid=mai
└── ou=contractors
~~~

Perform or explain:

1. Construct `Name oldDn` and `Name newDn` (relative to base) to move `uid=mai` from `ou=staff` to `ou=contractors` while keeping the RDN.
2. Identify the three locations where permissions must be checked when the server uses an OpenLDAP-like ACL model.
3. If the service account has permission to edit Mai's `mail` attribute yet moving is denied, in what order would you diagnose it?
4. If `uid=mai` already exists under `ou=contractors`, why must you not automatically delete the entry at the target DN and proceed?
5. If a move request times out, yet a subsequent lookup finds the entry at the new DN, how should you handle retrying?
6. How should searches scoped to `ou=staff` and DN references be reviewed after the move?

**Key takeaway:** Changing the parent means changing **the entry's DN position** via LDAP Modify DN. Spring LDAP provides `LdapTemplate.rename(oldDn, newDn)`, but the call only succeeds when **the source entry, destination parent, new DN, schema, server support scope, and relevant permissions** all align. Pay special attention to checking permissions on the **entry**, **old parent**, and **new parent** rather than checking only attribute-edit rights.

## References

- [RFC 4511, §4.9 — Modify DN Operation](https://www.rfc-editor.org/rfc/rfc4511#section-4.9): `newRDN`, `deleteOldRDN`, `newSuperior`, and DN modification semantics.
- [Spring LDAP — LdapTemplate API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html): `rename(...)` methods and LDAP operations.
- [OpenLDAP Administrator's Guide — Access Control](https://www.openldap.org/doc/admin26/access-control.html): ACL model with pseudo-attributes and permissions for Modify RDN operations.
- [Java Naming and Directory Interface — DirContext](https://docs.oracle.com/en/java/javase/25/docs/api/java.naming/javax/naming/directory/DirContext.html): JNDI interface with the `rename` operation inherited from `Context`.
