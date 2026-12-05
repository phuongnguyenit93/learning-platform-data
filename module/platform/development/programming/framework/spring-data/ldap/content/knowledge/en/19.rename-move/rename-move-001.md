# Renaming RDNs and Moving Entries with rename

> **Chapter:** Rename and Move  
> **Scope:** Spring Data LDAP — managing hierarchical directory entries via Spring LDAP `LdapTemplate` and the repository model.

In LDAP, an entry has a **Distinguished Name (DN)** that identifies its position in the directory tree. When changing the naming value at the beginning of the DN or moving the entry to another branch, the application must perform a **rename / ModifyDN** operation. Simply modifying Java attributes and calling `save(...)` does not mean the directory server will change the DN.

For example, an HR management system may need to:

- Change an employee's login ID from `lan` to `lan.nguyen`.
- Move a record from the active employee branch `ou=people` to the archive branch `ou=alumni`.
- Change both the entry name and the parent branch in **a single ModifyDN request**, if the server supports it.

This lesson explains these changes in the LDAP model, how to perform them with `LdapTemplate.rename(...)`, schema/permission constraints, and safe testing practices.

## 1. Reviewing DN, RDN, and Entry Position

Consider the directory tree:

~~~text
dc=example,dc=org
├── ou=people
│   └── uid=lan
└── ou=alumni
~~~

The employee's full DN:

~~~text
uid=lan,ou=people,dc=example,dc=org
~~~

| Component | Value | Meaning |
|---|---|---|
| **DN** | `uid=lan,ou=people,dc=example,dc=org` | Full distinguished name of the entry |
| **RDN** | `uid=lan` | Relative name of the entry with respect to its immediate parent |
| **Parent DN** | `ou=people,dc=example,dc=org` | Parent entry containing the current entry |
| **Base DN** | `dc=example,dc=org` | Root scope commonly used in the application's connection configuration |

A DN is composed of RDNs. The leftmost component in the standard LDAP string representation is the entry's own RDN; the trailing components describe the parent entries.

**Renaming an RDN** changes how the entry is named within the same branch. **Moving** changes the parent DN. Both changes can be requested at the same time:

| Operation | DN before | DN after |
|---|---|---|
| Rename RDN | `uid=lan,ou=people,dc=example,dc=org` | `uid=lan.nguyen,ou=people,dc=example,dc=org` |
| Move | `uid=lan,ou=people,dc=example,dc=org` | `uid=lan,ou=alumni,dc=example,dc=org` |
| Rename RDN and move | `uid=lan,ou=people,dc=example,dc=org` | `uid=lan.nguyen,ou=alumni,dc=example,dc=org` |

Changing a display attribute, such as `displayName`, is a regular **Modify** if that attribute is not part of the RDN. Conversely, changing the `uid` value used in `uid=lan` requires considering **ModifyDN**, so that the DN and the naming attribute do not become inconsistent.

## 2. How Does LDAP ModifyDN Work?

At the protocol level, the operation to use is **Modify DN** (commonly referred to as `ModifyDN` or `ModifyRDN`). The request has the following key components:

| Component | Role | Example |
|---|---|---|
| `entry` | Current DN of the entry whose name/position is being modified | `uid=lan,ou=people,dc=example,dc=org` |
| `newRDN` | New RDN required in the request | `uid=lan.nguyen` |
| `deleteOldRDN` | Whether to delete the old RDN attribute value or keep it | `TRUE` / `FALSE` |
| `newSuperior` | DN of the new parent entry, if moving branches | `ou=alumni,dc=example,dc=org` |

When only renaming the RDN, `newSuperior` is not provided and the parent DN is preserved. When only moving, `newRDN` still appears but can keep the same value as the current RDN.

**Common misconception about `deleteOldRDN`:** this determines whether to keep or remove **the old RDN attribute value in the entry**, not whether to delete the old entry or whether to change the DN.

For example, from `uid=lan` to `uid=lan.nguyen`:

- With `deleteOldRDN=TRUE`, the server may remove `uid: lan` and add/keep `uid: lan.nguyen` according to LDAP rules.
- With `deleteOldRDN=FALSE`, the server retains the `uid: lan` value; the `uid` attribute may additionally hold `lan.nguyen` if the schema allows multiple values.
- For single-valued naming attributes or stricter constraints, the result may be rejected if it violates the schema.

At the Spring LDAP layer, `LdapTemplate.rename(oldDn, newDn)` passes the DN change intent to the JNDI/provider layer. This API does not have a direct `deleteOldRDN` parameter; if business logic requires precise control over retaining/deleting RDN values, check the JNDI provider's configuration capabilities and verify by testing against a real server. Do not rely on the assumption that all servers handle this flag identically.

### LDIF Illustration

Renaming the RDN while remaining under `ou=people`:

~~~ldif
dn: uid=lan,ou=people,dc=example,dc=org
changetype: modrdn
newrdn: uid=lan.nguyen
deleteoldrdn: 1
~~~

Moving the newly renamed entry to `ou=alumni`:

~~~ldif
dn: uid=lan.nguyen,ou=people,dc=example,dc=org
changetype: moddn
newrdn: uid=lan.nguyen
deleteoldrdn: 1
newsuperior: ou=alumni,dc=example,dc=org
~~~

These are LDIF **change records** illustrating rename/move requests, not new entry definitions. Both `modrdn` and `moddn` represent change types related to ModifyDN; `newsuperior` specifies the new parent when moving branches.

## 3. Preconditions to Check Before Renaming

Before sending ModifyDN, check the following:

1. **Source entry exists:** the old DN must identify exactly one accessible entry.
2. **Target parent exists:** for example, `ou=alumni,dc=example,dc=org` must be a valid entry capable of holding the moved entry.
3. **Target DN does not conflict:** typically you cannot change to a DN already used by another entry. RDNs of direct child entries under the same parent must be distinct.
4. **New RDN is valid:** the attribute type used for naming must be allowed by the entry's schema; changing the value must not cause the entry to violate `MUST` or other schema constraints.
5. **Sufficient access rights:** the bind account needs permissions related to renaming, modifying the naming attribute, removing/moving the entry out of the old branch, and creating/placing the entry in the new branch per the server's ACL model.
6. **Server allows the move:** not every directory supports moving across all naming contexts or backends; some do not allow renaming entries that have children.
7. **Other dependencies are considered:** groups, managers, or external systems may be storing the old DN. Changing the DN does not automatically guarantee these references are updated.

**Distinguishing two types of duplicates:** if an entry has the same `uid` in two different branches, their DNs are still different. Standard schemas do not enforce unique `uid` across all branches by default. However, moving two entries to **the same target DN** will cause a conflict.

### Entries with Children and Subtree Impact

Suppose you need to change:

~~~text
ou=engineering,dc=example,dc=org
├── uid=lan
└── uid=binh
~~~

to:

~~~text
ou=product-engineering,dc=example,dc=org
├── uid=lan
└── uid=binh
~~~

This can be a **subtree rename**, which entails changing the DNs of child entries as well. Support, limits, and behavior depend on the directory server, backend, ACL policies, and tree rules. You should not assume calling `rename(...)` on a branch with children is safe or available on every LDAP server. Test this case separately before deploying.

## 4. Spring LDAP: Renaming RDNs with LdapTemplate.rename

**Spring Data LDAP** provides entry mapping to Java entities and operations via `LdapRepository`. For DN change operations, Spring LDAP's `LdapTemplate` provides a dedicated API:

~~~java
void rename(Name oldDn, Name newDn);
~~~

String-based overloads can also be used, but building DNs via `LdapNameBuilder` ensures proper escaping of RDN values.

### Base DN Configuration

Suppose Spring Boot configures:

~~~properties
spring.ldap.urls=ldaps://ldap.example.org:636
spring.ldap.base=dc=example,dc=org
~~~

When `ContextSource` already has base DN `dc=example,dc=org`, the DNs passed to `LdapTemplate` in the following examples are **DNs relative to that base**:

~~~text
uid=lan,ou=people
uid=lan.nguyen,ou=people
~~~

Do not manually append `dc=example,dc=org` again to relative DNs, as it may cause the server to receive an incorrect path. If `ContextSource` does not configure a base DN, the application must use DNs matching the actual connection scope. DN handling must be consistent between configuration and source code.

### RDN Rename Service Example

~~~java
import javax.naming.Name;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Service;

@Service
public class PersonDnService {

    private final LdapTemplate ldapTemplate;

    public PersonDnService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void renameUid(String oldUid, String newUid) {
        Name oldDn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", oldUid)
                .build();

        Name newDn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", newUid)
                .build();

        ldapTemplate.rename(oldDn, newDn);
    }
}
~~~

With the call:

~~~java
personDnService.renameUid("lan", "lan.nguyen");
~~~

The relative DN transitions from `uid=lan,ou=people` to `uid=lan.nguyen,ou=people`. Both DNs share the same parent, so the intent here is solely to rename the RDN.

**What happens to the entry?** The server processes the DN change request, updates the naming attribute according to ModifyDN semantics, and validates constraints. The entry is identified at the new DN if successful. There is no need to read the entire entry, delete the old entry, and create a new entry to simulate a rename operation.

**Why use `LdapNameBuilder`?** A user ID value might contain commas, equals signs, or special characters in DN syntax. With manual string concatenation:

~~~java
// Avoid:
String dn = "uid=" + input + ",ou=people";
~~~

a user could accidentally or intentionally cause the DN to be parsed into multiple components. `LdapNameBuilder.add("uid", input)` constructs the RDN using an API that handles DN escaping. For LDAP filter queries, a **separate filter escaping mechanism** must be used; DN escaping and filter escaping follow different rules.

## 5. Moving an Entry to Another Parent with rename

Moving in LDAP means changing the target DN to use a new parent. For example, moving an offboarded employee from the staff branch `ou=people` to `ou=alumni`, keeping the RDN `uid=lan`:

~~~java
import javax.naming.Name;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Service;

@Service
public class PersonMoveService {

    private final LdapTemplate ldapTemplate;

    public PersonMoveService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void moveToAlumni(String uid) {
        Name sourceDn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();

        Name targetDn = LdapNameBuilder.newInstance("ou=alumni")
                .add("uid", uid)
                .build();

        ldapTemplate.rename(sourceDn, targetDn);
    }

    public void renameAndMove(
            String oldUid, String newUid) {
        Name sourceDn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", oldUid)
                .build();

        Name targetDn = LdapNameBuilder.newInstance("ou=alumni")
                .add("uid", newUid)
                .build();

        ldapTemplate.rename(sourceDn, targetDn);
    }
}
~~~

The two methods demonstrate:

- `moveToAlumni("lan")`: changes parent `ou=people` → `ou=alumni`, keeping RDN `uid=lan`.
- `renameAndMove("lan", "lan.nguyen")`: changes both RDN and parent in a single `rename` call.

**Important limitation:** passing a new DN with a different parent only succeeds when the provider and server support the corresponding operation, the new parent is valid, and permissions are sufficient. Moving across naming contexts, different backends, or different directory servers may be rejected. `rename` is not an API for copying entries between two LDAP servers.

### Operation Flow Diagram

~~~mermaid
flowchart TD
    A["Application receives ID change / branch move request"] --> B["Build oldDn and newDn with LdapNameBuilder"]
    B --> C["LdapTemplate.rename(oldDn, newDn)"]
    C --> D["JNDI / LDAP ModifyDN"]
    D --> E{"Directory server accepts?"}
    E -->|Yes| F["Entry has new DN"]
    E -->|No| G["Return LDAP error; entry not changed as requested"]
    F --> H["Re-read new DN and verify related references"]
~~~

## 6. Impact on Entities and LdapRepository

In the object model, the DN is typically mapped via `@Id`:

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
public class DirectoryPerson {

    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "sn")
    private String surname;
}
~~~

After calling `LdapTemplate.rename(oldDn, newDn)`, keep in mind:

1. **DN is the identity in the directory:** searching by the old DN will no longer find the entry; you must look up by the new DN.
2. **Previously loaded Java objects are not automatically refreshed:** the `@Id` field of an object in memory may still hold the old DN. Reload the entry or update the object state according to the application flow.
3. **Repositories with a static base may not see the moved entry:** an entity with `@Entry(base = "ou=people")` is designed for that user branch. Once an entry moves to `ou=alumni`, you need an appropriate entity/repository or query scope if you still want to operate on the entry in the new branch.
4. **Do not treat changing `@Id` and calling `repository.save(...)` as the standard way to rename:** `save` is intended for writing/modifying entity state per mapping; DN change intent requires an explicit rename operation to avoid insert behavior, entry-exists errors, or modifying the wrong entry.
5. **DN references in other entries are not updated by default:** a group's `member` or a user's `manager` attribute may still contain the old DN. A directory may have automatic referential integrity features, but the application must verify this.

If a feature spans multiple branches, clearly define which repository manages entries in which branch. Changing `@Entry` base or modifying the Java entity does not automatically move records on the server.

### Verifying the Result After Rename

Example re-reading the `uid` attribute at the target DN:

~~~java
import javax.naming.Name;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;

// targetDn built earlier with LdapNameBuilder.
String uidAtTarget = ldapTemplate.lookup(
        targetDn,
        (AttributesMapper<String>) attrs ->
                (String) attrs.get("uid").get()
);
~~~

This pattern applies when the entry at the new DN has the `uid` attribute. In production code, handle cases where the attribute is not returned due to access permissions or non-existence. Also verify that the entry no longer exists at the old DN (unless duplicating), and check the actual RDN values if business logic depends on them.

## 7. Comparing Rename with Modify, Delete/Add, and Data Replacement

| Approach | When to use | Consequences to note |
|---|---|---|
| `ldapTemplate.rename(oldDn, newDn)` | Changing RDN, changing parent, or both within the same directory, when supported by the server | Preserves ModifyDN semantics; DN changes for any external references |
| `ldapTemplate.modifyAttributes(...)` | Modifying attribute values without the goal of changing the DN | Do not use as a substitute for ModifyDN to relocate an entry to another DN |
| Delete old entry then create new entry | Only when special data migration/copying is required and ModifyDN cannot be used | Risks losing server-managed attributes, permissions, history, references, and failing mid-way between the two steps |
| Change `@Id` on Java entity then `save(...)` | Should not be considered a DN change strategy | Repository mapping does not guarantee executing ModifyDN as intended |
| Copy across two directory servers | Requires a dedicated sync/migration design | A single ModifyDN cannot arbitrarily move data across servers |

**Example:** if an employee changes their display surname while the DN remains `uid=lan,ou=people,...`, usually only a Modify on `sn`/`cn` is needed. If the system decides the entry name must become `uid=lan.nguyen`, ModifyDN is required. Cases involving both profile data changes and DN changes require defining ordering, step-by-step error handling, and data consistency.

A successful ModifyDN operation is a single discrete request processed by the server. A sequence like `Modify + ModifyDN + reference updates` does not inherently form an atomic transaction across all LDAP directories. Retries, reconciliation, and recovery must be designed for multi-step workflows.

## 8. Common Errors and Diagnostics

The server may return LDAP result codes; Spring LDAP/JNDI translates those errors into application exceptions. Exact exception class names depend on the library version and exception translator, so record the **LDAP result code and server diagnostic message** when investigating.

| LDAP Code | Typical scenario | Resolution |
|---|---|---|
| `noSuchObject (32)` | Source DN or required parent does not exist | Check DN relative to base and parent entries |
| `invalidDNSyntax (34)` | Malformed DN/RDN syntax | Use `LdapNameBuilder`; check escaping |
| `insufficientAccessRights (50)` | Account lacks rename or move permissions | Check ACLs on source, target, and related attributes |
| `unwillingToPerform (53)` | Server/policy rejects the operation | Check backend limits, subtree restrictions, policies, and logs |
| `namingViolation (64)` | Naming rules or DIT disallow the new DN | Check naming constraints and entry placement |
| `objectClassViolation (65)` | Entry after RDN change is invalid per schema | Check naming attribute, `MUST`/`MAY` rules |
| `notAllowedOnNonLeaf (66)` | Server disallows operation on an entry with children | Verify subtree rename support and policy |
| `entryAlreadyExists (68)` | Target DN already has an entry | Choose a different DN or handle conflict |
| `affectsMultipleDSAs (71)` | Operation crosses naming context/DSA boundaries | Design a dedicated migration or choose a supported target |

The listed error codes are common possibilities, **not a strict one-to-one mapping**. The same situation may yield different codes depending on the directory server implementation.

**Practical diagnostic sequence:**

1. Log source and target DNs in a safely formatted way, avoiding unnecessary sensitive data.
2. Confirm the context base and relative DNs.
3. Check the existence of the source, target parent, and potential target name collision.
4. Check bind permissions and schema configuration.
5. Check whether the server allows ModifyDN with the new parent, entries with children, or the naming context in question.
6. If the DN change succeeds but the application cannot find the entry, re-check the repository's base/scope and any caches holding the old DN.

Do not automatically fall back to Delete/Add when a rename error occurs. Classify the root cause first, as Delete/Add can cause data loss or leave inconsistent partial state.

## 9. Security During Rename and Move

Securing LDAP renames involves transport security, API caller identity, and data boundaries:

- **Protected connections:** use LDAPS or StartTLS with proper certificate validation; never send bind passwords or sensitive data over unprotected connections.
- **Least privilege:** grant rename/move permissions on the exact required branches to the service account; do not use a directory administrator account for all application operations.
- **Restrict allowed targets:** for example, a "move employee to alumni" feature should only allow moves between predefined OUs; do not accept arbitrary target DNs supplied by users.
- **API-based DN construction:** assemble DNs from RDN values processed via `LdapNameBuilder`; validate that the resulting target DN structure actually resides within an allowed branch.
- **Change auditing:** log DN change events with actor, timestamp, source/target DNs, and outcome per security policy; do not log passwords or secrets inside attributes.
- **Post-move references and permissions:** an entry moved to a new OU may be subject to different ACLs and policies; verify read/write capabilities after relocation.

In particular, **DN escaping does not replace authorization**. A user may supply a syntactically valid value yet lack permission to place an entry in that branch or under that name. Both the application and the server must enforce proper authorization.

## 10. Integration Testing with a Directory

This lesson should be verified against a directory with **schema, branch structure, and ACL policies equivalent to the deployment environment**. An LDAP server for integration tests can be used, provided schema checking is enabled/ensured if you want to validate those constraints.

### Recommended Test Scenarios

| Scenario | Setup | Expected outcome |
|---|---|---|
| Successful RDN rename | `uid=lan` exists, `uid=lan.nguyen` does not exist | Entry readable at new DN; old DN no longer found |
| Successful move | Parent `ou=alumni` exists, server allows move | Entry moves from `ou=people` to `ou=alumni` |
| Simultaneous RDN rename and move | Both RDN and parent change | Entry reaches target DN after a single request |
| Duplicate target DN | Entry already exists at target DN | Server rejects without overwriting target entry |
| Non-existent target parent | `ou=missing` has not been created | Server rejects operation |
| Insufficient permissions | Bind with under-privileged account | Server rejects; entry position unchanged |
| RDN value with special characters | E.g., commas, equals signs, spaces | DN is escaped and parsed as a single valid RDN |
| Old RDN attribute value handling | Inspect `uid` values after rename | Verify retain/delete behavior of old RDN value matches server |
| Entry with children | Rename branch containing child entries | Verify server support and that all child DNs are handled as expected |
| Group references | `member` points to old DN | Verify reference update rules or related cleanup steps |
| Repository with fixed base | Move out of `ou=people` | Verify old query no longer covers the entry in the new branch |

### RDN Rename Testing Procedure

1. Create branches and a sample entry with a valid schema, e.g., `inetOrgPerson` with required attributes `cn` and `sn`.
2. Verify the source DN is present before calling the service.
3. Call `personDnService.renameUid("lan", "lan.nguyen")`.
4. Use `ldapTemplate.lookup(...)` or a base-scope query to read the entry at the new DN.
5. Confirm the old DN no longer identifies an entry; verify `uid` and business attributes remain intact.
6. Clean up test data at the new DN so subsequent test runs remain independent of previous results.

For move cases, additionally verify **the source branch no longer holds the entry**, **the target branch holds the entry**, and whether **references from other entries** are adjusted.

### Multi-Step Operational Scenario

Suppose an offboarding workflow both moves the employee to `ou=alumni` and removes them from groups:

~~~text
1. Verify source entry, target parent, and related groups
2. Execute ModifyDN
3. Verify entry at new DN
4. Update member/manager attributes still pointing to old DN if needed
5. Verify entire system state and record outcome
~~~

This is a business workflow consisting of multiple requests, not naturally a single atomic transaction. Define how to recover or resume if step 4 fails after step 2 has already succeeded. When allowing retries, check **the actual state of the source DN and target DN before re-sending** to avoid treating a previously succeeded rename as a data error.

## 11. Self-Check Questions

1. For the DN `uid=lan,ou=people,dc=example,dc=org`, what are the RDN and parent DN?
2. When moving from `ou=people` to `ou=alumni` while keeping the same `uid`, which part of the DN changes?
3. Why is editing `@Id` on an entity and calling `save(...)` not a reliable DN change strategy?
4. How does `deleteOldRDN` affect the naming attribute's values?
5. Why might a newly moved entry no longer appear in a repository with `@Entry(base = "ou=people")`?
6. If a group's `member` attribute still references the old DN after a rename, what feature or process needs to be checked?
7. What is the difference between escaping values in a **DN** and escaping input in an **LDAP filter**?

## 12. Conclusion and References

**Renaming RDNs and moving entries are identity/position changes in the LDAP tree.** The underlying operation is ModifyDN, exposed at the application layer in Spring LDAP via `LdapTemplate.rename(oldDn, newDn)`. Before execution, verify the source DN, target parent, DN collisions, schema, ACLs, and server limitations. Afterward, re-read the entry at the new DN and check related DN references.

Technical references for further reading:

- [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511): defines the ModifyDN operation, `newrdn`, `deleteoldrdn`, and `newSuperior`.
- [RFC 4512 — LDAP: Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512): DN/RDN model, entries, object classes, and DIT.
- [RFC 4514 — LDAP: String Representation of Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514): string representation and escaping of DNs.
- [RFC 2849 — LDAP Data Interchange Format (LDIF)](https://www.rfc-editor.org/rfc/rfc2849): `modrdn`, `moddn`, and `newsuperior` syntax in LDIF change records.
- [Spring LDAP Reference](https://docs.spring.io/spring-ldap/reference/): `LdapTemplate`, LDAP operations, and DN builder utilities.
