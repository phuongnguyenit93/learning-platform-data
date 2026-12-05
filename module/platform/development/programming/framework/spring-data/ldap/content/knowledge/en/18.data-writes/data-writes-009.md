# Deleting Entries with Children and Designing Operation Order

An LDAP entry can contain many child entries. For example, an OU `ou=engineering` may hold users, sub-groups, and team OUs. When you need to delete that entire branch, issuing a delete directly on the parent OU typically fails: standard LDAP only allows `DeleteRequest` to delete leaf entries, i.e., entries with no subordinate entries.

Therefore, deleting a directory branch requires an **operation order**. You must delete the deepest entries first, and only then delete the parent entry. Spring LDAP provides `LdapTemplate.unbind(dn, true)` to perform recursive unbinding; for certain directory servers, a server-side subtree-delete control may be available. These approaches differ in support scope and error handling, so choose based on the directory in use and subtree size.

This lesson belongs to the **Data Writes** chapter of the `SPRING_DATA_LDAP` module. The module covers accessing LDAP directories via Spring Data LDAP repositories and mapping hierarchical entries to Java objects, including DNs, `objectClass`, schemas, repositories, `LdapTemplate`, CRUD, safe filters, connection security, and testing. This lesson focuses on deleting entries that have children, choosing a deletion strategy, and designing operation order to avoid leaving a subtree in a half-deleted state.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain why a standard LDAP `DeleteRequest` only deletes leaf entries.
- Recognize the `notAllowedOnNonLeaf` (66) result code.
- Construct a post-order deletion sequence: children first, parent afterward.
- Distinguish deleting a single entry, deleting descendants while keeping the root, and deleting an entire subtree including the root.
- Use `LdapTemplate.unbind(Name)` and `unbind(Name, true)` appropriately.
- Understand that Spring LDAP recursive unbind traverses and deletes descendants on the client side.
- Know when a directory-server-specific subtree-delete control can be used.
- Plan previews, authorization, scope bounds, and result verification.
- Handle partial failures, retries, concurrent writers, and lost connections.
- Write integration tests for multi-level trees and deletion failure scenarios.

## 2. The LDAP Tree Model and Parent-Child Relationships

A directory organizes entries in a distinguished-name tree. Example:

~~~text
dc=example,dc=org
└── ou=departments
    ├── ou=engineering
    │   ├── uid=lan
    │   ├── uid=minh
    │   └── ou=platform
    │       └── uid=an
    └── ou=finance
        └── uid=hoa
~~~

Each entry has a unique DN in the tree:

| Entry | DN |
|---|---|
| OU Engineering | `ou=engineering,ou=departments,dc=example,dc=org` |
| User Lan | `uid=lan,ou=engineering,ou=departments,dc=example,dc=org` |
| OU Platform | `ou=platform,ou=engineering,ou=departments,dc=example,dc=org` |
| User An | `uid=an,ou=platform,ou=engineering,ou=departments,dc=example,dc=org` |

In this tree, `ou=engineering` has subordinate entries `uid=lan`, `uid=minh`, and `ou=platform`. OU Platform in turn has user An as a child entry.

When deleting OU Engineering, all descendants must be handled. Deleting the parent OU first leaves child entries dangling, and directory structure rules disallow that under a standard `DeleteRequest`.

### 2.1. Leaf entries and non-leaf entries

- **Leaf entry**: an entry with no subordinate entries. For example, `uid=lan` if it contains no child entries.
- **Non-leaf entry**: an entry with at least one subordinate entry. For example, `ou=engineering` in the tree above.

An entry can be a leaf today and become a non-leaf after a child entry is added. Therefore, a pre-delete check is only a snapshot at the moment of inspection; if another writer creates a child afterward, deletion can still fail.

## 3. Why Can't `DeleteRequest` Delete an Entry with Children?

RFC 4511 Section 4.8 describes the Delete operation. `DelRequest` carries the DN of the entry to delete, and the server may only delete a leaf entry. If the entry still has subordinate entries, the server returns `notAllowedOnNonLeaf`, LDAP result code 66. [RFC 4511 — Section 4.8 Delete Operation](https://www.rfc-editor.org/rfc/rfc4511#section-4.8) · [RFC 4511 — Result Codes](https://www.rfc-editor.org/rfc/rfc4511#section-4.1.9).

Example:

~~~text
DeleteRequest:
ou=engineering,ou=departments,dc=example,dc=org
~~~

If `uid=lan` or `ou=platform` still exists underneath, deleting OU Engineering cannot succeed with a standard `DeleteRequest`.

Common result codes:

| LDAP result code | Name | Meaning in Deletion Flow |
|---:|---|---|
| 0 | `success` | Target entry deleted |
| 32 | `noSuchObject` | Target DN does not exist or was not found in naming context |
| 50 | `insufficientAccessRights` | Bind identity lacks permission to delete the entry or part of the subtree |
| 53 | `unwillingToPerform` | Server refuses operation due to policy or custom constraints |
| 66 | `notAllowedOnNonLeaf` | Entry still has subordinate entries |
| 11 | `adminLimitExceeded` | May occur on some subtree-delete operations with processing limits |

Do not catch every deletion error and turn it into "entry does not exist". Result codes distinguish wrong operation order, wrong DN, missing permissions, and server limits.

### 3.1. Delete does not dereference aliases

RFC 4511 specifies that the server does not dereference aliases when locating the target entry of a `DeleteRequest`. If a DN points to an alias entry, the request acts on the alias entry itself per server rules; it does not delete the object the alias points to. When previewing a subtree containing aliases, distinguish alias entries from target objects and never implicitly expand deletion scope across aliases.

## 4. Ordering Rule: Children First, Parent Afterward

The right order is a **post-order traversal** of the tree:

1. Visit each child.
2. Delete all descendants of the child.
3. Delete the child itself.
4. Once all children are gone, delete the parent.

For the Engineering tree:

~~~text
Start:
ou=engineering
├── uid=lan
├── uid=minh
└── ou=platform
    └── uid=an

Valid deletion order:
1. uid=lan
2. uid=minh
3. uid=an
4. ou=platform
5. ou=engineering
~~~

The order among sibling branches may vary if they are independent. The key constraint is that every entry must be deleted before its ancestor.

### 4.1. Ordering example by DN depth

If a subtree snapshot contains full DNs and all DNs share the same base, entries with more RDNs generally sit deeper. You can sort by descending depth:

~~~java
List<LdapName> deletionOrder = treeReader.findSubtreeIncludingRoot(rootDn);

deletionOrder.sort(
    Comparator.comparingInt(LdapName::size).reversed()
);

for (LdapName dn : deletionOrder) {
    ldapTemplate.unbind(dn);
}
~~~

`findSubtreeIncludingRoot` is an application method that finds the entire subtree and returns full DNs including the root. This example is valid only when the snapshot is complete, all DNs belong to the same naming context, and no new entries are added during deletion.

Never use string length of the DN (`String.length()`) to infer depth. Escapes, Unicode, and RDN value lengths do not reflect tree depth.

### 4.2. Flow diagram

~~~mermaid
flowchart TD
    A["Determine root DN"] --> B["Preview entire subtree"]
    B --> C{"Scope and permissions valid?"}
    C -- "No" --> X["Stop, do not delete"]
    C -- "Yes" --> D["Block or coordinate writers"]
    D --> E["Delete leaf entries"]
    E --> F{"Children remain?"}
    F -- "Yes" --> E
    F -- "No" --> G["Delete parent"]
    G --> H["Verify subtree is gone"]
~~~

## 5. Three Subtree Deletion Strategies

Three approaches are common:

| Strategy | How It Works | Suitable When |
|---|---|---|
| Manual traversal and leaf-first deletion | Application discovers children, deletes deepest first, then parent | Fine-grained per-entry control, auditing, and custom business rules needed |
| Spring LDAP recursive unbind | `LdapTemplate` traverses subcontexts and deletes descendants recursively | Moderate-sized subtree, preferring Spring LDAP API |
| Server-side subtree-delete control | Sends `DeleteRequest` with a server-supported extension control | Directory supports the control, large subtree, and limits are verified |

There is no single subtree-deletion mechanism universal to every LDAP server. Standard RFC 4511 `DeleteRequest` deletes only leaves; subtree-delete controls are server extensions and must not be assumed simply because a server supports LDAPv3.

## 6. Using `LdapTemplate.unbind` Properly

Spring LDAP offers these overloads:

- `unbind(Name dn)` or `unbind(String dn)`: deletes one entry; the entry must be a leaf.
- `unbind(Name dn, boolean recursive)` or the corresponding String overload: optionally deletes all subcontexts/descendants.

`LdapOperations` documentation specifies that if `recursive` is `false` and the entry has children, the operation fails. `LdapTemplate` also exposes the helper `deleteRecursively(DirContext, Name)` to remove all subcontexts including the starting entry. [Spring LDAP — LdapOperations.unbind](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapOperations.html) · [Spring LDAP — LdapTemplate](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html).

Example deleting a leaf:

~~~java
ldapTemplate.unbind(
    "uid=lan,ou=engineering,ou=departments"
);
~~~

Example deleting a subtree including OU Engineering and its descendants:

~~~java
ldapTemplate.unbind(
    "ou=engineering,ou=departments",
    true
);
~~~

If `ContextSource` configures base DN `dc=example,dc=org`, the DNs in these examples are relative to that base. If no base is configured, pass the full DN for the naming context. Always keep your service's DN convention consistent; never double-append the base DN.

### 6.1. `recursive=true` deletes the root entry as well

This is an easy mistake: `unbind(rootDn, true)` deletes the root and all its descendants. If the business requirement is **delete only child entries and keep the parent OU**, iterate over the root's children and delete each child subtree rather than calling recursive unbind directly on the root.

Example:

~~~text
Root to keep:
ou=engineering,ou=departments,dc=example,dc=org

Entries to delete:
uid=lan,...
uid=minh,...
ou=platform,...
~~~

After deletion, OU Engineering still exists, empty. These are two different scopes and should be clearly separated in API/service methods.

### 6.2. Spring recursive unbind is not a single `DeleteRequest`

Recursive unbind is performed by Spring LDAP via `DirContext` and subcontext traversal. It differs from a server-side control instructing the directory to delete a subtree in one `DeleteRequest`.

Consequences:

- Multiple LDAP commands may be sent sequentially.
- A mid-way error can leave part of the subtree deleted.
- There is no guarantee that the entire subtree is deleted atomically.
- You must re-inspect the directory after errors or timeouts.

Never treat `recursive=true` as a transaction spanning all child entries.
## 7. Manual Subtree Traversal with `DirContext`

When step-by-step control is required, use `LdapTemplate.executeReadWrite` to operate on a `DirContext`. The idea is to list direct children, close the enumeration, recursively delete each child subtree, and only then unbind the current entry.

The following example illustrates an implementation for moderate-depth trees:

~~~java
import java.util.ArrayList;
import java.util.List;

import javax.naming.NameClassPair;
import javax.naming.NamingEnumeration;
import javax.naming.NamingException;
import javax.naming.directory.DirContext;
import javax.naming.ldap.LdapName;
import javax.naming.ldap.Rdn;

import org.springframework.ldap.core.LdapTemplate;

public class DirectoryTreeDeleter {

    private final LdapTemplate ldapTemplate;

    public DirectoryTreeDeleter(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void deleteSubtree(LdapName rootDn) {
        ldapTemplate.executeReadWrite(ctx -> {
            deleteRecursively(ctx, rootDn);
            return null;
        });
    }

    private void deleteRecursively(
            DirContext ctx,
            LdapName dn) throws NamingException {

        for (LdapName childDn : directChildren(ctx, dn)) {
            deleteRecursively(ctx, childDn);
        }

        // Delete current entry only after all children are gone.
        ctx.unbind(dn);
    }

    private List<LdapName> directChildren(
            DirContext ctx,
            LdapName parentDn) throws NamingException {

        List<LdapName> children = new ArrayList<>();
        NamingEnumeration<NameClassPair> result = ctx.list(parentDn);

        try {
            while (result.hasMore()) {
                NameClassPair child = result.next();

                LdapName childDn = (LdapName) parentDn.clone();
                childDn.add(new Rdn(child.getName()));

                children.add(childDn);
            }
        } finally {
            result.close();
        }

        return children;
    }
}
~~~

`LdapName` stores RDNs from right to left. `add(Rdn)` appends an RDN to the end of the internal component list; when rendered as a DN string, the newly added RDN becomes the leftmost component—the child's RDN. That is why the code clones the parent and adds the RDN returned by `list`.

In JNDI, names passed to `DirContext` are relative to the active context. `list(parentDn)` enumerates direct bindings beneath the parent; each result's name is relative to that parent. This example assumes the LDAP provider returns each child as a valid RDN parseable by `Rdn`. [Java SE — DirContext](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/directory/DirContext.html) · [Spring LDAP — executeReadWrite](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapOperations.html).

### 7.1. Why close the enumeration before deleting?

`directChildren` reads all child names into a list and closes the `NamingEnumeration`. The recursive loop begins afterward.

This avoids keeping a search/list enumeration open while modifying the very branch being enumerated. It also makes each level's snapshot explicit: only children observed during that `list` call are processed.

Still, this remains a per-level snapshot. If another writer adds a child after `list` completes, `ctx.unbind(parentDn)` can fail with `notAllowedOnNonLeaf`. For stable deletion, coordinate writers or use a lock/maintenance window.

### 7.2. Deleting only descendants while keeping the root

To keep an empty root, split the operation: list the root's direct children, call `deleteRecursively` on each child, and omit `ctx.unbind(rootDn)`.

~~~java
public void deleteChildrenOnly(LdapName rootDn) {
    ldapTemplate.executeReadWrite(ctx -> {
        for (LdapName childDn : directChildren(ctx, rootDn)) {
            deleteRecursively(ctx, childDn);
        }
        return null;
    });
}
~~~

Name methods to make the deletion scope explicit. Avoid a generic method named `deleteDepartment` that sometimes deletes the root and sometimes keeps it via an obscure boolean.

### 7.3. Limitations of manual recursion

Recursion is readable, yet it has limits:

- Each level allocates a child list and holds a call stack frame until the subtree is deleted.
- Extremely deep trees increase stack depth.
- Large subtrees hold a write `DirContext` open for a long duration.
- A mid-way failure leaves some parts deleted and others intact.
- `list` can encounter referrals, restricted permissions, or provider-specific errors.

For very deep/large trees, consider an iterative algorithm with an explicit stack, batching, or a server-side control if supported by the directory. Always test against the real server type and version.

## 8. Active Directory Subtree-Delete Control

Microsoft Active Directory supports the `LDAP_SERVER_TREE_DELETE_OID` control with OID:

~~~text
1.2.840.113556.1.4.805
~~~

This control is sent alongside an LDAP Delete operation to ask the Domain Controller to delete the entire subtree under the specified entry, including the root entry itself. It is an AD-specific extension, not default RFC 4511 `DeleteRequest` behavior. [Microsoft — LDAP_SERVER_TREE_DELETE_OID](https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-adts/b8ee2305-b0eb-41be-894f-b94b5d29ca9e).

Key points:

- The control requires no `controlValue`; any value is ignored.
- The server requires appropriate permissions and may reject based on policy or object state.
- A single request processes at most 16,384 objects.
- If the server cannot delete the entire tree in one request, it leaves the root undeleted and returns `adminLimitExceeded` / `ERROR_DS_TREE_DELETE_NOT_FINISHED`.
- Descendants processed before hitting the limit may already be deleted; therefore never treat this error as "nothing changed".
- Microsoft documentation permits resending the tree-delete request until `success` is received; before retrying in an application, re-verify the root and target scope.

[Microsoft — Tree-delete Operation](https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-adts/12616f59-c05d-4b4e-8026-2a65db152342) · [Microsoft — LDAP_SERVER_TREE_DELETE_OID control](https://learn.microsoft.com/en-us/previous-versions/windows/desktop/ldap/ldap-server-tree-delete-oid).

### 8.1. Checking if the server supports the control

An LDAP server's RootDSE exposes the `supportedControl` attribute advertising supported control OIDs. For AD, verify OID `1.2.840.113556.1.4.805` before selecting this strategy.

Never assume every server understands that OID. Another LDAP server may reject the control or return `unavailableCriticalExtension` if sent as critical when unsupported.

### 8.2. Tree-delete control vs. Spring recursive unbind are two different mechanisms

| Property | Spring `unbind(dn, true)` | AD tree-delete control |
|---|---|---|
| Who traverses the tree? | Spring/client via JNDI | Domain Controller |
| How it deletes | Multiple ordered unbind operations | One `DeleteRequest` with control |
| Scope | Root and descendants | Root and descendants |
| Atomicity | No atomic transaction across the whole tree | May make partial progress when hitting limits; root stays undeleted |
| Compatibility | Spring LDAP API, provider/JNDI dependent | Only directory servers supporting the OID |
| Per-entry control | Easier to insert per-step auditing/logic | Less opportunity to intervene between entries |

`LdapTemplate.unbind(dn, true)` does not automatically send the AD tree-delete control. To use the control, configure/send it via the appropriate LDAP API and verify provider/server support.

## 9. Previewing and Confirming Scope Before Deletion

Subtree deletion can affect hundreds or thousands of entries. Before executing, run a read-only preview step.

A deletion plan should capture:

- Exact root DN.
- Whether the root lies under a naming context/base DN the service is allowed to manage.
- Descendant count and maximum depth.
- Entry types to be deleted: users, groups, OUs, service accounts, application configs.
- Whether system entries, replication agreements, service accounts, or protected objects exist in the branch.
- External references that could be affected.
- Service account identity executing the deletion and required permissions.
- Person/workflow approving the scope.

A preview DTO might look like:

~~~java
public record SubtreeDeletePlan(
    LdapName rootDn,
    int entryCount,
    int maximumDepth,
    List<LdapName> protectedEntries,
    String planId
) {}
~~~

This is an illustrative model. `entryCount` should include the root if the final strategy deletes the root. If the preview detects protected entries, the service should stop or require a dedicated handling workflow rather than silently skipping them and still deleting ancestors.

### 9.1. Do not use overly broad filters as deletion targets

Never build a filter from untrusted input and feed search results straight into deletion. The root DN must be validated against server-side policies; search filters must be parameterized/escaped properly per LDAP syntax.

If the service allows deleting by `ou` or `uid`, resolve the business identifier to a unique DN, display a preview, and re-verify before starting.

### 9.2. Naming context and referral boundaries

A subtree search may hit referrals or other naming contexts depending on directory configuration. Never assume every entry visible under a base can be deleted over the same bind connection or same server.

With AD, referrals can appear when searches cross naming context/domain boundaries. Verify scope and endpoints; do not ignore partial results and treat the preview list as complete without a dedicated referral-handling strategy.

## 10. Handling Permissions and Protecting Critical Entries

The bind identity must have permission to delete every entry in the subtree. Permission to delete a parent does not automatically imply permission to delete all children if ACLs differ.

Scenarios to anticipate:

- Service account can delete the OU but lacks permission to delete child users.
- An entry is guarded by an ACL or server-specific protection flag.
- Server refuses to delete a system object or infrastructure-role object.
- Referrals or children exist in another naming context.
- A child entry is created while the operation is running.

Grant least-privilege permissions scoped to the target OU and send service account credentials only over TLS. Never elevate the service account to domain administrator just to push a deletion through.

### 10.1. Safeguards against accidental deletion

A subtree deletion service can enforce simultaneously:

1. Caller holds the business role permitting OU deletion.
2. Root DN belongs to an allowlisted naming context.
3. Preview count does not exceed a configured threshold.
4. No protected entries exist in the subtree.
5. A plan ID or confirmation token tied to the preview is present.
6. The snapshot is re-verified right before deletion.

If the count changes between preview and execution, require a fresh preview or halt for operator review. Never proceed with a stale plan when the subtree has changed significantly.

## 11. Coordinating Writers and Handling Race Conditions

Even if preview reports an OU has 20 descendants, another application may add a 21st child before deletion finishes. Then:

1. The service deletes several leaves.
2. Another writer adds a new child entry.
3. The service reaches the step to delete the parent.
4. The LDAP server returns `notAllowedOnNonLeaf`.

This cannot be fixed by retrying only the parent forever while a writer keeps creating children.

Coordination strategies:

- Place the OU into maintenance state in the application before deleting.
- Block APIs that create new entries under that root.
- Use a distributed lock keyed by root DN if multiple service instances can operate concurrently.
- Set a timeout for maintenance and release the lock in `finally`.
- After locking out writers, regenerate the preview or verify entry counts before deleting.

LDAP does not provide a transaction wrapping an entire standard subtree delete. An application lock coordinates only writers that respect that lock; it does not block external administrators or applications. If external writers exist, use a maintenance window or directory-level policy/ACL to block child creation.

### 11.1. Two concurrent deletions on the same root

If two workers delete the same subtree simultaneously, both may list children and one deletes an entry before the other. The second worker may receive `noSuchObject`, or errors because a parent/child disappeared.

Never unconditionally treat every `noSuchObject` as success. Only accept a "deleted" state once the service re-verifies that the target entry and in-scope descendants are gone, and that the current request still belongs to the same plan/root identity.

### 11.2. Do not hold locks for long periods without timeouts

Recursive deletion can run for a long time. Locks must have a lease/timeout, heartbeat, or recovery mechanism in case the process crashes. If the lease expires while deletion is still running, writers could resume creating children. Therefore, renew the lock as progress continues or persist maintenance state until reconciliation finishes.
## 12. Subtree Deletion Is Not an Atomic Transaction

An LDAP Delete operation applies to a single entry. When an application deletes multiple entries in order, each unbind is a separate operation. If the 5th operation fails, the first four entries are already deleted while the rest remain.

Example:

~~~text
Plan:
uid=lan        -> success
uid=minh       -> success
uid=an         -> success
ou=platform    -> insufficientAccessRights
ou=engineering -> not executed yet
~~~

Actual state after failure:

~~~text
ou=engineering
├── uid=minh       (deleted)
├── uid=lan        (deleted)
└── ou=platform    (still exists)
    └── uid=an     (deleted)
~~~

There is no automatic rollback to recreate deleted entries. Recreating entries may fail to restore operational attributes, UUIDs, timestamps, ACLs, password hashes, or server-managed relationships.

Therefore, subtree deletion should be designed as a stateful workflow, not treated as a simple CRUD command.

### 12.1. Persisting progress and per-entry outcomes

A progress record can store:

~~~java
public record DeleteItemResult(
    LdapName dn,
    String status,
    String ldapErrorCode,
    String message
) {}
~~~

Suggested application statuses:

| Status | Meaning |
|---|---|
| PLANNED | Entry is in the snapshot to delete |
| DELETE_STARTED | Service started sending delete |
| DELETED | Server returned success or verified entry is gone |
| FAILED | Server returned a definite error; entry still exists |
| OUTCOME_UNKNOWN | Connection lost before receiving response; re-read state needed |
| SKIPPED | Entry excluded from scope per approved policy |

Never store passwords, secrets, or full sensitive attributes in the journal. Only store the DN, plan ID, timestamp, outcome, and correlation ID needed for recovery.

## 13. Retries and Reconciliation After Failure

Retries must be driven by current directory state. Never blindly replay an old delete list without checking which entries are already gone.

Recovery procedure:

1. Re-read the root DN and check whether the root still exists.
2. If the root remains, list the current subtree from the server.
3. Reconcile the live list against the saved plan/journal.
4. Identify which entries are deleted, still present, or inaccessible.
5. Check whether any writer created additional children.
6. Re-run leaf-first deletion on remaining entries after approval to resume.
7. Upon completion, verify the root and descendants are no longer in scope.
8. Mark the plan completed, or record exactly what could not be deleted and why.

### 13.1. Distinguishing `noSuchObject` from success

If a delete request returns `noSuchObject`, the entry may have been deleted by an earlier run or another actor. Yet it could also mean a wrong DN, wrong base DN, or that the entry was moved.

Mark `DELETED` only after the service verifies the DN is no longer at the expected location and reconciles with the right root/plan. For systems with audit requirements, record which source deleted the entry if determinable.

### 13.2. Connection loss after sending delete

If the client sends a `DeleteRequest` and loses the connection before receiving `DeleteResponse`, the outcome is unknown. The server may have deleted the entry or not yet processed the request.

Safe behavior:

- Do not assume the request failed simply because the client timed out.
- Reconnect to the appropriate authoritative directory.
- Look up the target DN and inspect parent/descendants.
- If the entry remains, verify identity and permissions before retrying.
- If the entry is gone, confirm state in the plan and proceed with the rest.

Never retry a subtree-control request or recursive workflow in a way that could expand scope beyond the original plan.

## 14. Handling Common Errors

| Error | Common Cause | Resolution |
|---|---|---|
| `notAllowedOnNonLeaf` (66) | Parent still has children or writer just created one | List current children, delete leaf-first, coordinate writers |
| `noSuchObject` (32) | Wrong DN, entry already deleted or moved | Verify DN/base and plan; do not silently ignore |
| `insufficientAccessRights` (50) | ACL lacks permission to delete an entry in the subtree | Identify denied DN and request minimum appropriate permissions |
| `unwillingToPerform` (53) | Policy, object protection, or server constraint | Read diagnostic message; check entry type and policy |
| `adminLimitExceeded` (11) | Subtree-delete control exceeded server limit | For AD tree-delete, verify partial progress and resend per server docs |
| `referral` (10) | Entry belongs to another naming context/server | Resolve referral or handle via authoritative endpoint |
| Timeout / connection reset | No response received | Reconnect and reconcile state before retrying |

LDAP server diagnostic messages may contain deployment details. Log them only under controlled logging; never return raw diagnostic strings to external callers if they expose internal DNs, hostnames, or policies.

## 15. Impact on References and Data Outside the Subtree

Deleting an entry does not automatically clean up every reference to that entry elsewhere. LDAP schemas may have DN-valued attributes such as `member`, `manager`, `uniqueMember`, or custom attributes. Referential integrity behavior depends on server and configuration.

Before deleting, identify:

- Which groups contain DNs of users in the subtree.
- Which entries point to managers/owners inside the subtree.
- Which applications cache or store DNs in databases, caches, or messages.
- Whether any linked attributes or referential-integrity plugins automatically update/remove references.
- Which relationships must preserve audit history even after the target entry is gone.

In Active Directory, certain linked attributes have server-managed semantics; do not generalize that behavior to every DN-valued attribute or every LDAP server.

### 15.1. Ordering between removing references and deleting entries

If the schema/server does not automatically maintain references, the business workflow may need to:

1. Find references outside the subtree.
2. Remove or replace references per policy.
3. Verify no blocking references remain.
4. Delete the subtree in leaf-first order.
5. Update databases/caches after the directory confirms the outcome.

If references belong to audit history, retain them in business systems using a stable identifier and a "directory object deleted" status rather than erasing history.

Never treat `member` or `manager` like a database foreign key guaranteed to cascade-delete. LDAP servers do not implement universal cascading for all attributes by default.
## 16. Performance and Limits on Large Subtrees

When a subtree has many entries, cost is not limited to the number of `DeleteRequest`s. There is also the cost of search/list calls, bind contexts, round trips, replication, ACL evaluation, and server index updates.

Factors to evaluate:

- **Count limit**: the server may cap search results returned.
- **Time limit**: searches or operations may exceed allowed execution time.
- **Paging**: large subtree snapshots require paged search to avoid truncated results from size limits.
- **Referral**: part of the subtree may belong to another naming context.
- **Connection lifetime**: recursive traversal keeps a context open for a long time.
- **Depth**: deep recursion increases stack usage and makes duration unpredictable.
- **Replication**: large deletions can create substantial load on replication topology.
- **Server policy**: certain entries carry protection flags or custom policies.

Never begin deletion if the preview step was truncated by a size limit or partial result. Without knowing the full subtree, deletion order and scope cannot be guaranteed.

### 16.1. Batching and checkpointing

For very large subtrees, split work into batches of leaf entries:

1. Take a snapshot or traverse branch by branch.
2. Record batch DNs along with the plan ID.
3. Delete the batch of leaf entries.
4. Verify the batch completed.
5. Persist a durable checkpoint.
6. Move to the next branch.
7. Delete parents only after all descendants are confirmed gone.

If using paging, handle paging cookies properly per session/context and server. Never persist a page cookie and reuse it on a different connection if the implementation/server ties cookies to a session.

### 16.2. When should you use AD's tree-delete control?

Consider the AD tree-delete control when:

- The endpoint is genuinely Active Directory supporting the OID.
- The root DN and scope have been previewed/approved.
- The service account holds appropriate permissions.
- The 16,384-object-per-request limit is accounted for.
- Procedures exist to handle `adminLimitExceeded` and partial progress.
- Tested against the corresponding AD version/domain policy.

If per-entry auditing or custom per-child business rules are required, client-side traversal may fit better despite extra round trips.

## 17. Designing a Stateful Deletion Service

A production service should separate planning, execution, and verification:

~~~java
public interface SubtreeDeleteService {

    SubtreeDeletePlan preview(LdapName rootDn);

    SubtreeDeleteResult execute(
        SubtreeDeletePlan plan,
        DeleteApproval approval
    );

    SubtreeDeleteResult reconcile(String planId);
}
~~~

These types are illustrative abstractions. Plan states might be:

~~~text
CREATED
  -> PREVIEWED
  -> APPROVED
  -> DELETING
  -> PARTIALLY_DELETED
  -> VERIFYING
  -> COMPLETED

Error branches:
  -> FAILED
  -> OUTCOME_UNKNOWN
  -> NEEDS_REVIEW
~~~

Important rules:

- Bind each plan to the root DN, directory endpoint, preview timestamp, and expected count.
- Bind approval to a specific plan; never reuse an old approval for a different root.
- If the snapshot changes significantly, transition to `NEEDS_REVIEW`.
- On mid-way failure, record the last processed DN and corresponding error.
- Reconciliation reads live state from the directory, not only from the journal.
- Mark `COMPLETED` only after verifying the entire scope is gone.

### 17.1. Do not write the journal first and assume the operation occurred

You may record `DELETE_STARTED` before sending the request, yet that state only indicates the client prepared to execute. If the process crashes immediately afterward, the entry may still exist.

Record `DELETED` after receiving a success response. If it is unknown whether a response arrived, record `OUTCOME_UNKNOWN` and trigger reconciliation.

The journal helps recover control flow; the directory remains the source of truth for whether an entry still exists.

## 18. Testing with an LDAP Directory

Unit tests can verify post-order logic using a mock tree, but integration tests are needed to verify real server behavior.

A sample fixture:

~~~text
ou=delete-test,dc=example,dc=org
├── ou=team-a
│   ├── uid=lan
│   └── uid=minh
└── ou=team-b
    └── uid=an
~~~

Essential test cases:

1. Deleting a single leaf succeeds.
2. Deleting a parent with children returns `notAllowedOnNonLeaf` or the corresponding exception.
3. Recursive unbind deletes all descendants and the root.
4. Children-only deletion preserves the root.
5. One child lacking permissions halts the operation in a partial state.
6. A concurrently created child causes parent deletion to fail.
7. Non-existent DN is handled per idempotency policy.
8. Referrals/size limits are detected and never treated as a complete snapshot.
9. For AD, the tree-delete control is tested separately on an AD test domain.
10. After completion, re-searching the root/subtree confirms no in-scope entries remain.

### 18.1. Testing order with a fake directory

In unit tests, record the deletion sequence emitted by your algorithm:

~~~java
List<String> deleted = new ArrayList<>();

treeDeleter.delete(
    root,
    dn -> deleted.add(dn.toString())
);

assertThat(deleted).containsExactly(
    "uid=lan,ou=team-a,ou=delete-test,dc=example,dc=org",
    "uid=minh,ou=team-a,ou=delete-test,dc=example,dc=org",
    "ou=team-a,ou=delete-test,dc=example,dc=org",
    "uid=an,ou=team-b,ou=delete-test,dc=example,dc=org",
    "ou=team-b,ou=delete-test,dc=example,dc=org",
    "ou=delete-test,dc=example,dc=org"
);
~~~

This example assumes `treeDeleter` uses the same depth-first sibling order as the fixture. If an implementation traverses siblings in a different order, assert the invariant: every child must appear before its parent, rather than hardcoding sibling ordering.

### 18.2. Integration tests must create isolated fixtures

Never use an OU containing live data as a test target. Create a dedicated `test`-prefixed naming context/OU, populate child entries, execute deletion, and verify results.

Clean up fixtures in `finally` or test teardown; if a test fails midway, teardown must remove remaining entries using leaf-first order or a recursive helper.

## 19. Logging, Auditing, and Metrics

Subtree deletion is a high-impact administrative operation. Audit events should record:

- Plan ID and correlation ID.
- Policy-masked root DN.
- Directory endpoint or directory key.
- Bind identity/service account (never log credentials).
- Planned entry count and deleted entry count.
- Deletion strategy: manual, Spring recursive, or server control.
- Start/end timestamps.
- Final outcome and LDAP result code.
- Remaining entry count after reconciliation.
- Actor/approval reference.

Metrics may include:

- `ldap_subtree_delete_entries_planned`
- `ldap_subtree_delete_entries_deleted`
- `ldap_subtree_delete_duration`
- `ldap_subtree_delete_failures`
- `ldap_subtree_delete_partial`
- `ldap_subtree_delete_reconcile_required`

Never log all attributes of an entry. DNs can contain user names, emails, or organizational data; mask or hash them per policy if verbatim storage is unnecessary.

## 20. Pre-Production Checklist

| Check | Criterion |
|---|---|
| Correct root DN? | Resolved and verified against naming context |
| Correct scope? | Preview includes exact descendants and root as required |
| Distinguish keep-root vs. delete-root? | API methods clearly express semantics |
| Correct order? | Leaf/deepest entries deleted before ancestors |
| Complete snapshot? | No unhandled size limits/referrals/partial results |
| Writers coordinated? | New child creation blocked or coordinated |
| Sufficient permissions? | Service account holds delete rights on exact entries |
| Protected entries? | Policies and exceptions verified |
| External references? | Evaluated `member`/`manager` and application data |
| Partial failure handling? | Journal, retries, and reconciliation |
| Timeout handling? | Unknown outcomes verified before retrying |
| Subtree limits? | Clear count, depth, time, and batch limits |
| Using AD tree-delete? | Verified OID, permissions, and server limits |
| Integration tests? | Tested against same directory server type |
| Auditing? | Plan ID, actor, result codes, and counts |
| Rollback plan? | Appropriate backup/export/restore or recovery workflow |

## 21. Practice Exercises

### Exercise 1 — Why can't the parent be deleted?

Create an OU with two child users. Call `unbind(parentDn)` and observe the exception/result code. Explain the meaning of `notAllowedOnNonLeaf` (66).

### Exercise 2 — Designing post-order

Given a four-level tree with multiple siblings, write a valid deletion order and explain why every child must be deleted before its parent.

### Exercise 3 — Keeping the root

Write a method that deletes all descendants of an OU while keeping the OU itself. Compare it with `unbind(rootDn, true)`.

### Exercise 4 — Recursive unbind vs. tree-delete control

Compare Spring recursive unbind with the AD tree-delete control in terms of request count, support scope, auditing, and partial failures.

### Exercise 5 — Concurrent writer

While the service deletes a subtree, another request creates a new child. Explain why parent deletion fails and propose how to coordinate writers.

### Exercise 6 — Retrying after timeout

The client loses the connection right after sending delete. Design a reconciliation step to determine whether the entry was deleted before retrying.

### Exercise 7 — Subtree larger than AD limit

An AD tree-delete request exceeds the object limit. Explain `adminLimitExceeded`, partial progress, and how to continue without expanding deletion scope.

### Exercise 8 — Group references

A group outside the subtree has a `member` DN pointing to a user about to be deleted. Identify what referential-integrity behavior the server has and decide the processing order.

### Exercise 9 — Truncated preview results

The preview search hits a size limit or referral. Why must deletion not start from the partial list? Design paging/referral resolution.

### Exercise 10 — Auditing and recovery

Design a journal for a subtree deletion that may take several minutes. Define statuses, checkpoints, and the `COMPLETED` condition.

## 22. Conclusion and References

Standard LDAP `DeleteRequest` deletes only leaf entries. When deleting an entry with children, you must delete descendants from deepest up to the root, or use a subtree-delete control supported by your specific directory server.

Spring LDAP provides `LdapTemplate.unbind(dn, true)` to delete a root and its descendants using client-side recursion. This mechanism is convenient, yet it does not form an atomic transaction across the whole subtree. With Active Directory, `LDAP_SERVER_TREE_DELETE_OID` can perform server-side tree deletion, though it is an AD-specific extension with limits and partial progress to handle.

Production designs need complete previews, permission and scope checks, writer coordination, progress persistence, per-entry error handling, and post-timeout reconciliation. Clearly distinguish deleting the root with descendants from deleting descendants while keeping the root, and evaluate DN references outside the subtree beforehand.

Official documentation:

- [RFC 4511 — LDAPv3, Section 4.8 Delete Operation](https://www.rfc-editor.org/rfc/rfc4511#section-4.8)
- [RFC 4511 — LDAP Result Codes](https://www.rfc-editor.org/rfc/rfc4511#section-4.1.9)
- [Spring LDAP — LdapOperations API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapOperations.html)
- [Spring LDAP — LdapTemplate API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html)
- [Spring LDAP — ContextExecutor API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/ContextExecutor.html)
- [Java SE 17 — DirContext API](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/directory/DirContext.html)
- [Microsoft — LDAP_SERVER_TREE_DELETE_OID](https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-adts/b8ee2305-b0eb-41be-894f-b94b5d29ca9e)
- [Microsoft — Tree-delete Operation](https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-adts/12616f59-c05d-4b4e-8026-2a65db152342)
- [Microsoft — LDAP_SERVER_TREE_DELETE_OID control code](https://learn.microsoft.com/en-us/previous-versions/windows/desktop/ldap/ldap-server-tree-delete-oid)
