# Deleting Leaf Entries and Subtrees with Child Entries in Spring LDAP

In an LDAP directory service, deleting a single account at the bottom of the tree is relatively straightforward. However, if an application needs to delete an entire department, an archive subtree, or a region containing multiple child entries, a standard delete operation will be rejected by the server. When switching to recursive deletion, new risks appear: a misidentified DN can cause the application to delete many unintended entries, while an interrupted deletion can leave a partially cleaned tree behind.

This lesson belongs to the **Modify and delete** chapter of **Spring LDAP**. You will distinguish leaf entries from parent entries, understand LDAP Delete principles, perform deletions using `LdapTemplate` and JNDI, organize child-before-parent subtree deletions, and handle errors, permissions, and safe testing. The examples assume the application has configured a `ContextSource` with base DN `dc=example,dc=org` and the LDAP server permits the corresponding operations.

## 1. Leaf Entries and Branches with Child Entries

LDAP organizes entries into a **Directory Information Tree (DIT)**. Every entry has a **Distinguished Name (DN)**; a child entry's DN extends its parent's DN by prepending a Relative Distinguished Name (RDN) on the left.

Consider this directory tree:

~~~text
dc=example,dc=org
└── ou=people
    ├── uid=linh                         [leaf entry]
    ├── uid=an                           [leaf entry]
    └── ou=archive                       [parent entry]
        ├── uid=old-a                    [leaf entry]
        └── ou=contractors               [parent entry]
            └── uid=old-b                [leaf entry]
~~~

From this structure:

- `uid=linh,ou=people,dc=example,dc=org` is a **leaf entry** because it has no direct child entries.
- `ou=archive,ou=people,dc=example,dc=org` is a **non-leaf entry** because it contains `uid=old-a` and `ou=contractors`.
- `uid=old-b,ou=contractors,ou=archive,ou=people,dc=example,dc=org` is a deeper leaf entry.
- `ou=people,dc=example,dc=org` is a major branch containing many entries unrelated to cleaning up the archive.

**Whether an entry is a leaf is determined by parent–child hierarchy in the DIT, not by the number of attributes or references.** For example, a group entry whose `member` attribute holds many user DNs can still be a leaf entry if it has no child entries underneath it in the tree.

### Relative Names vs. Full DNs

If `ContextSource` is configured with base `dc=example,dc=org`, Spring LDAP APIs generally accept DNs **relative** to this base:

| Object | Full DN | DN passed to `LdapTemplate` when base is set |
|---|---|---|
| Linh's account | `uid=linh,ou=people,dc=example,dc=org` | `uid=linh,ou=people` |
| Archive folder | `ou=archive,ou=people,dc=example,dc=org` | `ou=archive,ou=people` |
| Contractors branch | `ou=contractors,ou=archive,ou=people,dc=example,dc=org` | `ou=contractors,ou=archive,ou=people` |

Do not append `dc=example,dc=org` again to a relative DN if `ContextSource` already uses it as the base. Setting the wrong base or confusing relative and full DNs can cause the operation to target the wrong object or return `noSuchObject`.

## 2. Standard LDAP Delete Only Deletes a Single Leaf Entry

Under the LDAPv3 model, a standard **Delete** operation takes the DN of **one entry** to delete. The server accepts it only when that entry **has no child entries**, the caller has sufficient permissions, and all other constraints are satisfied.

~~~mermaid
flowchart TD
    A["Send Delete with entry DN"] --> B{"Does entry exist and is it accessible?"}
    B -->|No| C["Return appropriate error: noSuchObject or access rights"]
    B -->|Yes| D{"Does entry have children?"}
    D -->|Yes| E["Reject: notAllowedOnNonLeaf (66)"]
    D -->|No| F{"Permissions and policies valid?"}
    F -->|No| G["Reject operation"]
    F -->|Yes| H["Delete leaf entry"]
~~~

Key points to remember:

1. **Deleting an entry** removes the LDAP object itself and all of its attributes; it is not merely deleting an attribute.
2. **Deleting a parent entry does not automatically cascade to children.** If children remain, the standard LDAP result is `notAllowedOnNonLeaf` with result code **66**.
3. **References do not equal tree hierarchy.** A group containing `member: uid=linh,...` does not make the user entry a "child" of the group.
4. **Delete is not a soft delete by default.** Never assume a recycle bin or undo exists. Some systems have separate features (such as tombstones or a recycle bin), which must be configured and tested independently.

Do not confuse **LDAP protocol Unbind** (closing an LDAP session) with Spring LDAP's **`LdapTemplate.unbind(Name)`** method (deleting the specified entry). Their names are similar, but their purposes are completely different.

## 3. Deleting a Leaf Entry with `LdapTemplate`

In Spring LDAP, the standard API to delete an entry is:

~~~java
ldapTemplate.unbind(relativeDn);
~~~

Example repository deleting an account with RDN `uid=linh` under `ou=people`:

~~~java
import javax.naming.Name;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public final class PersonDirectory {
    private final LdapTemplate ldapTemplate;

    public PersonDirectory(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void deleteLeafPerson(String uid) {
        Name relativeDn = LdapNameBuilder.newInstance()
                .add("ou", "people")
                .add("uid", uid)
                .build();

        ldapTemplate.unbind(relativeDn);
    }
}
~~~

Purpose of each part:

- `LdapNameBuilder` constructs the DN from RDN components and handles DN escaping properly; this is much safer than concatenating `uid=` with user input.
- When `ContextSource` has base `dc=example,dc=org`, `relativeDn` represents `uid=<value>,ou=people`.
- `ldapTemplate.unbind(relativeDn)` instructs the server to delete **the exact entry at that DN**. Returning successfully does not imply other systems have deleted related data or references.
- `LdapTemplate` manages the JNDI context lifecycle for the operation, so the repository does not need to open or close `DirContext` manually.

In the explanation above, `LdapTemplate` is a bean configured with LDAP URL, base DN, bind account, and secure connection settings. The code assumes the caller's business permissions have already been checked; an application should never expose an endpoint that deletes arbitrary DNs supplied directly as user strings.

> In real applications, deleting an account requires business workflows such as invalidating login sessions, cleaning up group references, checking retention policies, and recording audit logs. LDAP Delete does not perform any of those automatically.

### What If the Entry Does Not Exist, Has Children, or Lacks Permissions?

`unbind` does not typically return `false` on failure; instead, Spring LDAP translates JNDI/server errors into LDAP data access exceptions. Common outcomes include:

| LDAP Result | Code | Meaning in Delete Operation |
|---|---:|---|
| `success` | 0 | Server accepted deleting the specified entry |
| `noSuchObject` | 32 | DN does not exist or a parent path component was not found |
| `insufficientAccessRights` | 50 | Bind identity lacks delete permission; sometimes parent entry permission is also required |
| `unwillingToPerform` | 53 | Server refuses due to a specific policy or state |
| `notAllowedOnNonLeaf` | 66 | Target entry still has child entries |
| `invalidDNSyntax` | 34 | DN has invalid syntax |

The exact Java exception thrown depends on the Spring LDAP version, JNDI provider, and server policy. Never use a broad `catch (Exception)` assuming every failure means "not found".

If business rules require an **idempotent** operation ("if the entry is already gone, treat it as done"), handle only the missing-entry case after verifying the exact DN. Never treat permission errors or non-leaf errors as success.

## 4. Deleting Entries with Plain JNDI and Context Closing Responsibility

Sometimes an application needs JNDI-level access to integrate server-specific features. With JNDI, you can delete an entry using a method such as `DirContext.destroySubcontext(Name)` after obtaining an authorized context.

~~~java
import javax.naming.Name;
import javax.naming.directory.DirContext;

import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.ldap.support.LdapUtils;

public void deleteLeafWithJndi(
        ContextSource contextSource,
        String uid) {

    Name relativeDn = LdapNameBuilder.newInstance()
            .add("ou", "people")
            .add("uid", uid)
            .build();

    DirContext ctx = null;
    try {
        ctx = contextSource.getReadWriteContext();
        ctx.destroySubcontext(relativeDn);
    } catch (javax.naming.NamingException e) {
        // In production code, classify the error and map it to an appropriate business exception.
        throw new IllegalStateException("LDAP delete failed", e);
    } finally {
        LdapUtils.closeContext(ctx);
    }
}
~~~

In direct JNDI code, **the code that acquires the context owns the responsibility of closing/returning it**. Even if deletion fails, the `finally` block executes. Conversely, when calling `ldapTemplate.unbind(...)`, let Spring LDAP manage the context.

Avoid passing long-lived `DirContext` instances across multiple requests or sharing them across threads. When connection pooling is enabled, closing the context typically **returns the connection to the pool**; forgetting `close()` can exhaust the pool even when LDAP Delete succeeds.

## 5. Why Can't a Branch with Children Be Deleted Directly?

Suppose you need to delete `ou=archive,ou=people` and everything underneath it. Calling directly:

~~~java
Name archiveDn = LdapNameBuilder.newInstance()
        .add("ou", "people")
        .add("ou", "archive")
        .build();

ldapTemplate.unbind(archiveDn);
~~~

In the example tree, this fails with `notAllowedOnNonLeaf (66)` because `ou=archive` still has children.

Standard LDAP Delete does not mean "delete the entire subtree". To delete a subtree on a server supporting standard LDAP Delete, the client must **delete child entries first, and only then delete the parent entry**.

For the example tree, a valid deletion order is:

~~~text
Step 1: uid=old-b,ou=contractors,ou=archive,ou=people
Step 2: ou=contractors,ou=archive,ou=people
Step 3: uid=old-a,ou=archive,ou=people
Step 4: ou=archive,ou=people
~~~

At step 2, `ou=contractors` has become a leaf. At step 4, `ou=archive` has also become a leaf. The first two steps can swap order with step 3 as long as the child-before-parent invariant holds.

This is a **post-order traversal** strategy: descend to the deepest branches, delete leaves, and work back up to delete parents.

~~~mermaid
flowchart TD
    A["Select root DN to delete"] --> B["List direct child entries"]
    B --> C{"Any child entries remaining?"}
    C -->|Yes| D["Recursively delete each child subtree"]
    D --> B
    C -->|No| E["Delete the current entry itself"]
    E --> F["Return result to parent branch"]
~~~

Note: this is a **sequence of multiple operations**; client-side recursive deletion is not atomic like a single transaction.

## 6. Deleting a Subtree with Spring LDAP

Some Spring LDAP versions provide the overload:

~~~java
ldapTemplate.unbind(relativeDn, true);
~~~

The `true` parameter requests recursive deletion of child entries as supported by `LdapTemplate`. This is convenient once you have verified the exact branch to clean up:

~~~java
import javax.naming.Name;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public final class ArchiveDirectory {
    private final LdapTemplate ldapTemplate;

    public ArchiveDirectory(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void deleteArchiveSubtree() {
        Name archiveDn = LdapNameBuilder.newInstance()
                .add("ou", "people")
                .add("ou", "archive")
                .build();

        // Dangerous if the DN is wrong: many entries will be deleted.
        ldapTemplate.unbind(archiveDn, true);
    }
}
~~~

**This is a training example, not a bulk-delete endpoint ready to expose directly in production.** Before applying it, verify the Spring LDAP version, permission limits, and directory server data characteristics. The recursive parameter only lets the application execute the necessary delete steps; it does not guarantee atomicity, automatic rollback, or unconditional support on every server.

### How Do `unbind(dn)` and `unbind(dn, true)` Differ?

| Call | Meaning | Outcome When DN Has Children |
|---|---|---|
| `ldapTemplate.unbind(dn)` | Deletes only the entry at DN | Usually fails with `notAllowedOnNonLeaf` |
| `ldapTemplate.unbind(dn, false)` | Non-recursive delete, if overload is available | Equivalent to leaf-entry deletion |
| `ldapTemplate.unbind(dn, true)` | Requests deleting the subtree, child-before-parent per implementation | Succeeds if the client can see and delete every entry involved |

**Never interpret `true` as the LDAP server granting special permission to bypass ACLs.** Every single delete operation remains subject to server permissions and policies. Systems with referrals, partitions, ACL-hidden entries, search limits, or concurrent modifications can cause subtree deletion to fail midway.

If the project uses `LdapClient` instead of `LdapTemplate`, check the delete API in your specific version; do not assume every fluent variant offers an equivalent recursive option. Systems using ODM must also respect the same "children before parent" rule.

## 7. Implementing Post-Order Deletion Manually When Needed

When the framework does not offer a suitable option or you need fine-grained control, you can design the workflow around this pattern:

1. Resolve the **root DN** from a trusted source and verify it resides inside an allowed deletion branch.
2. List **direct child entries** using search scope `ONELEVEL` at the root. Do not confuse it with `SUBTREE`, which includes the root and deeper levels depending on the API.
3. For each child entry, repeat from step 2 down to the leaves; executing sequentially makes error handling easier to control.
4. Delete each leaf entry using standard Delete.
5. Once no children remain, delete the branch root.
6. Read back to verify the branch no longer exists, or report any remaining items.

**Pseudocode:**

~~~text
deleteSubtree(rootDn):
    verifyWithinAllowedDeleteRoot(rootDn)
    children = searchOneLevel(rootDn)

    for each childDn in children:
        deleteSubtree(childDn)

    deleteSingleEntry(rootDn)
~~~

This is an **algorithmic model**, not a production-ready implementation. You still need paging handling, size limits, proper handling of search-returned DNs, conditional retries, timeouts, concurrent change handling, and auditing.

### Why Does Search Scope Matter?

Suppose there are two branches:

~~~text
ou=people,dc=example,dc=org
├── uid=linh
└── ou=archive
    └── uid=old-a
~~~

If the goal is only to delete archive, but the application mistakenly searches from base `ou=people` with scope `SUBTREE`, the result set will also include `uid=linh`. Therefore, the **search base** is a critical safety boundary; an `(objectClass=*)` filter alone does not protect against accidental deletion.

A useful practice is separating the **allowed deletion scope** from the **specific target scope**. For example, all archive cleanup operations may only run beneath `ou=archive,ou=people,dc=example,dc=org`, rejecting `ou=people` or `dc=example,dc=org` even if passed by the caller.

**DNs must be parsed as DNs**, using `javax.naming.ldap.LdapName` or a dedicated helper rather than checking scope with `String.endsWith()`. String comparisons can overlook escaping rules, valid alternate DN representations, or mistake a character suffix for an actual ancestor relationship.

## 8. Behavior When Subtree Deletion Fails Midway

Suppose an archive subtree has 500 entries. The application deletes 320 entries and then hits an insufficient-permissions error on one child entry.

The resulting state can be:

- Entries already deleted **remain deleted**; recursive deletion does not roll back automatically.
- Undeleted entries remain in the DIT.
- The parent entry also remains, because one or more child entries could not be deleted.
- Re-running from the start may encounter `noSuchObject` for already-deleted entries if the workflow reuses an old DN list; decide how business logic should handle this.

Common failure scenarios include:

| Scenario | Consequence | How to Handle |
|---|---|---|
| One child entry lacks delete permission | Branch cannot be completed | Stop, report the failing DN, and inspect ACLs |
| New entry is created during cleanup | Parent still has children at delete time | Lock creation at the business layer or coordinate cleanup windows |
| Entry already deleted by another process | Query/delete receives `noSuchObject` | Verify idempotency rules and allowed scope |
| Server timeout or connection drop | Unclear if last command was applied | Read actual state before retrying |
| Referral or ACL-hidden branch | Client cannot traverse/delete completely | Verify scope, bind identity, and referral policy |
| Search hits size/time limit | Child list is incomplete | Implement proper paging/limits; never delete parent while children remain |

**Never blindly retry a recursive operation.** Before retrying, query the actual state, re-verify the root DN, and bound the operation count. If the workflow strictly requires high consistency, add a business-level "mark disabled/write-lock" phase and an observable/recoverable batch cleanup process.

## 9. Subtree Deletion and Server-Specific Mechanisms

Some directory services offer **proprietary tree-delete features** outside standard LDAP Delete. For example, Active Directory provides **LDAP_SERVER_TREE_DELETE_OID** (control OID `1.2.840.113556.1.4.805`) for server-side tree deletion when server settings and permissions support it.

Distinguish clearly:

- **Client-side deletion**: Spring LDAP or JNDI code traverses and deletes entries in proper order across multiple requests.
- **Server-assisted tree deletion**: the client sends a special request with a vendor control/extension. Permissions, failure behavior, logging, and recovery depend on the directory product.
- **Soft delete/marking**: the application transitions or flags entry status per business logic; this is not standard LDAP Delete. Server recycle bin features also have their own mechanics and prerequisites.

Do not assume an Active Directory control works on OpenLDAP, ApacheDS, or all LDAP servers. Only use vendor-specific features after reading the product documentation and testing in the target environment; many implementations impose administrative privilege requirements or unexpected side effects.

## 10. Relationships with Groups, References, and Other Systems

Deleting a user entry can impact related data even when the entry is a leaf. For example:

~~~ldif
dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: developers
member: uid=linh,ou=people,dc=example,dc=org
~~~

If you delete `uid=linh,ou=people,dc=example,dc=org`, the `member` value in the group may **still remain**. Standard LDAP does not automatically enforce foreign-key constraints like a relational database. Some servers offer a *referential integrity* plugin or reference-update mechanism, but it must be explicitly enabled and verified.

Before deleting, check:

- Do groups using `member`, `uniqueMember`, or server-specific membership mechanisms reference the target DN?
- Do other applications store the entry's DN, uid, or identifier key in databases, caches, or tokens?
- Is the account currently used for binding or granting service access?
- Are there data retention, auditing, or incident recovery requirements?

If membership must be removed, that operation is **modifying an attribute** on the group entry, distinct from **deleting an entry**. Ordering should be orchestrated at the business layer with an error-handling plan since these operations do not share a single transaction.

## 11. Safety Controls Before Bulk Deletion

Subtree deletion is a high-impact operation. For production applications, establish a **preview → confirm → delete → reconcile** workflow:

| Stage | Action Required | Reason |
|---|---|---|
| **Target resolution** | Build the DN from trusted data; verify it belongs to an allowed subtree | Avoid deleting the base or an out-of-scope branch |
| **Preview** | List DNs to be deleted, count entries, inspect data and structure | Operators can see the blast radius |
| **Guardrails** | Restrict root DN, entry count, object classes, execution window, and authorized identities | Limit damage from misconfiguration/bad input |
| **Preparation** | Take appropriate backups, verify restore procedure, block concurrent writes if needed | Ensure recovery path and avoid race conditions |
| **Execution** | Use TLS, least-privilege account, audit logging; delete children before parent | Protect credentials and enforce proper order |
| **Reconciliation** | Re-check DIT, group references, errors, and remaining entry count | Verify whether cleanup truly completed or items remain |

**Never expose an API that accepts any arbitrary DN and calls `unbind(dn, true)` without checks.** Even if the bind account has broad LDAP permissions, application users must never implicitly hold permission to delete arbitrary subtrees.

### Example of Designing a Deletion Boundary

Suppose business rules only allow purging **one predefined archive folder**:

~~~java
public void purgeArchive() {
    Name archiveDn = LdapNameBuilder.newInstance()
            .add("ou", "people")
            .add("ou", "archive")
            .build();

    // Root is built from trusted configuration, not arbitrary HTTP input.
    // Preview and operational confirmation happen before calling this method.
    ldapTemplate.unbind(archiveDn, true);
}
~~~

This reduces API-design errors; real projects must also add authorization, environment restrictions, auditing, concurrent-change checks, and recovery capability.

Do not grant directory-wide admin privileges to a process that only needs to delete under `ou=archive` if the LDAP server supports scoped ACLs. All bind credentials must be transmitted securely and kept out of logs. Use LDAPS or StartTLS with properly configured server certificate verification.

## 12. Distinguishing Delete, Modify, Rename, and Disable

Several business needs use the word "delete", even though the right LDAP operation differs:

| Goal | Appropriate Operation | Impact |
|---|---|---|
| Permanently remove a childless user entry | `unbind(dn)` / LDAP Delete | Entry disappears from the DIT |
| Remove an entire archive branch | Post-order delete or controlled tree delete | Multiple entries are removed |
| Remove an email from an account | Modify, e.g. remove `mail` attribute | Entry remains intact |
| Remove a user from a group | Modify `member` attribute on the group entry | Both user and group remain |
| Move a user to another branch | Rename/Modify DN | Changes DN rather than simply deleting and recreating |
| Revoke login while keeping history | Disable/lock state per directory server policy | Entry remains; exact mechanism depends on server |

In many systems, **disabling first and deleting after a retention period** is a sounder business choice than immediate deletion. However, disabled state and login enforcement do not have one universal attribute across all LDAP servers.

## 13. Testing Delete Operations in Spring LDAP

Do not merely test that a Java method throws no exceptions; verify the directory tree state after the operation.

**Minimum test scenarios:**

1. **Successful leaf deletion:** create a test entry `uid=temp` under a test branch; call `unbind` and verify the entry is gone.
2. **Deleting a nonexistent leaf:** confirm the application handles `noSuchObject` according to its idempotency policy.
3. **Attempting standard delete on a parent with children:** verify the server rejects it with `notAllowedOnNonLeaf` behavior and does not silently delete children.
4. **Deleting a multi-level subtree:** build a three-level tree; run recursive or post-order deletion; verify only the target subtree's entries are removed.
5. **Out-of-scope protection:** verify sibling entries or other branches, such as `uid=linh,ou=people`, remain intact.
6. **Mid-flight failure:** simulate insufficient permissions on one entry or drop the connection; inspect partial result reporting and controlled retry behavior.
7. **Concurrent changes:** another process creates a child entry between preview and delete; observe how the application reacts rather than deleting unexpectedly.
8. **Recovery:** practice restoring from backup in an isolated environment to confirm the recovery plan works in practice.

An isolated test LDAP environment with schema, ACLs, and configuration close to production yields much stronger validation than mocks that only check `unbind` was invoked. When testing, use a dedicated test subtree and never point at live production data.

### Guided Practice Exercise

Suppose you are assigned to clean up this branch:

~~~text
ou=sandbox,dc=example,dc=org
├── uid=demo-1
├── uid=demo-2
└── ou=expired
    └── uid=demo-3
~~~

Tasks:

1. Identify which DNs can be deleted first using standard LDAP Delete.
2. Give a valid deletion order for the entire `ou=sandbox` branch.
3. What happens if you try to delete `ou=sandbox` right at the start?
4. If the process stops after deleting two users, how should the application handle a re-run?
5. Propose a way to verify that the operation did not delete any entry outside `ou=sandbox`.

**Solution hints:** The initial leaves are `uid=demo-1`, `uid=demo-2`, and `uid=demo-3`. Delete `uid=demo-3` before deleting `ou=expired`; delete the remaining leaves and only then delete `ou=sandbox`. Deleting the root immediately while children exist raises an error like `notAllowedOnNonLeaf (66)`. After a mid-way stop, re-query the tree instead of blindly replaying the old list; distinguish already-gone DNs from permission/infrastructure errors. Fix a trusted root DN and reconcile entries outside the target branch as well.

## 14. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| "Calling `unbind` on a parent automatically deletes all users underneath." | Standard delete removes only one leaf entry; deleting a tree requires recursion or a vendor feature. |
| "A group with many members is a non-leaf entry." | The `member` attribute is a reference; parent–child hierarchy is determined by DNs in the DIT. |
| "`unbind(dn, true)` always works like a transaction." | Client-side recursion can execute multiple commands; failing midway leaves partial state. |
| "Checking that a DN string ends with `dc=example,dc=org` is safe enough." | Must verify true DN hierarchy, allowed base, permissions, and business scope. |
| "The server removes group references automatically." | Depends on plugins/configuration; must check and update if required. |
| "Deleting a nonexistent entry and lacking permission are the same." | `noSuchObject` differs from `insufficientAccessRights`; never mask errors. |
| "Granting admin privileges fixes subtree delete errors." | Proper ordering and policy are needed; higher privileges do not fix broken algorithms or wrong scope. |
| "Having a backup means you can delete freely." | Restores must be tested; many downstream systems may be impacted before restoration finishes. |

## References

- [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511): definition of the Delete operation, error codes, and protocol behavior.
- [RFC 4512 — LDAP: Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512): DN model, entry tree, and schema.
- [Spring LDAP Reference](https://docs.spring.io/spring-ldap/reference/): `LdapTemplate`, `ContextSource`, and entry modification operations.
- [Spring LDAP API — LdapTemplate](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/LdapTemplate.html): check the `unbind` overloads for your library version.
- [Microsoft LDAP_SERVER_TREE_DELETE_OID](https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-adts/): protocol documentation and controls for Active Directory; verify version-specific documentation before deployment.

## Key Takeaways

**Standard LDAP Delete removes a single leaf entry; to delete a subtree with children, you must delete children before the parent**, or use a server-supported tree-delete feature. In **Spring LDAP**, `LdapTemplate.unbind(dn)` performs standard entry deletion, while recursive overloads such as `unbind(dn, true)` can perform subtree deletion when supported by your library version. Every delete workflow must constrain the root DN, enforce ACLs, use secure TLS connections, handle partial failures, and reconcile afterwards. Deleting the right target matters far more than deleting quickly, because standard LDAP Delete provides no automatic undo.
