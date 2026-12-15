# ACL

## 1. An ACL represents permissions per resource

**ACL — Access Control List** is a mechanism attached to a resource to describe which principals may perform which access rights on that resource. NIST defines an ACL as a list of system entities permitted to access a resource together with the granted access modes. [NIST, access control list](https://csrc.nist.gov/glossary/term/access_control_list)

For example, a document might allow An to read, allow the Accounting group to update content, and allow Chi to manage sharing. That list belongs to the specific document, not as a blanket permission across every document in the application.

```text
Resource: document:d-104

user:an          → read
group:accounting → read, update_content
user:chi         → read, update_content, manage_acl, delete
```

ACLs commonly appear in operating systems, file systems, storage repositories, and collaboration applications. However, calling them ACLs does not mean they share the same evaluation algorithm, inheritance rules, or way of combining allow and deny entries.

In an IAM platform, an ACL answers one part of the authorization question: “Does this identity have permission to perform this action on this resource?”. It must be combined with the authenticated identity, account status, tenant scope, and organizational constraints of the system.

A successful login only establishes an accepted identity context. It does not automatically add the user to the ACL of every resource.

## 2. What does an ACL contain?

An entry in an ACL is commonly called an **ACE — Access Control Entry**. The concrete representation varies by platform, but when reading an ACE you must identify at least the principal, the permission set, and the resource to which the entry applies.

| Component | Question to answer | Example |
|---|---|---|
| Resource | Which object is being protected? | `document:d-104` |
| Principal or trustee | Which identity or set of identities does the permission apply to? | `user:an`, `group:accounting` |
| Permission or access right | What actions is the principal allowed to perform? | `read`, `update_content` |
| Effect, if supported by the system | Does this entry allow or deny? | `ALLOW`, `DENY` |
| Scope, if present | Does it apply only to the current object or to which child objects? | Current document only |
| Source and administrative metadata | Where did this entry come from, who changed it, and which revision? | Direct grant, revision 17 |

Not every ACL has an explicit effect field. An allow-only ACL can deny implicitly when no matching permission is found. You should not simply add a `deny` field to a data structure and assume you have complete conflict-resolution semantics.

### 2.1. A principal needs a stable identifier

A principal can be a user, a group, or a workload, depending on system capabilities. For applications with multiple principal types, type and ID should be distinguished:

```text
USER:user-42
GROUP:accounting-7
WORKLOAD:report-exporter
```

Storing only a string `42` without a namespace can cause a user and a group with the same ID to collide. Similarly, using a display name or email as a permission identifier can cause errors when a name changes or an email is reassigned to someone else.

If IAM accepts identities from multiple issuers, external identities must be mapped to internal principals according to explicit rules. Two tokens from two different issuers with the same subject string do not necessarily represent the same person.

An ACL does not authenticate identities itself. The backend must determine the principal from a verified authentication context, not by taking a client-controlled `userId` from the request body to perform permission checks.

### 2.2. Permissions must align with business actions

For a document, actions might be split as follows:

```text
read_metadata      View publishable metadata
read               Read content
update_content     Modify content
delete             Delete the document
manage_acl         Manage grants within permitted limits
transfer_owner     Transfer ownership
export             Generate or download exports per product contract
```

This is an illustrative permission set. A system may group or split actions differently, but must publish their concrete meaning.

There is no universal rule that `write` always includes `read`, or that `read` always includes bulk export permission. If a product uses an “Editor” role to include both reading and editing, it must define the mapping from that role to the permission set.

ACL management permission should also not be implicitly bundled into content updates. Someone who edits a spreadsheet is not necessarily permitted to share it with the entire organization.

### 2.3. Owner is not an automatic conclusion

A resource owner may be granted ACL management permissions by product rules or granted certain special rights by the platform. You must not infer from the name “owner” that the person bypasses all controls.

In the article’s example, data access permissions and ACL management permissions are explicitly recorded. Constraints such as an active account and a valid tenant are still checked. Having created a document does not allow a user to bypass a suspended account status.

## 3. An ACL is the object-oriented view of an access matrix

Access permissions can be pictured as a matrix where rows are resources and columns are subjects:

| Resource | An | Accounting Group | Chi |
|---|---|---|---|
| `document:d-104` | read | read, update_content | read, update_content, manage_acl, delete |
| `document:d-105` | No grant | read | read |
| `document:d-106` | read | No grant | No grant |

The ACL of `d-104` corresponds to viewing one row: which permissions that resource grants to which principals.

The question “Which resources does Chi have permissions on?” follows the direction of a column. An ACL system can build an index to answer that, but reading a single resource’s ACL does not automatically provide the complete picture of all of Chi’s permissions.

Nor should a subject-indexed permission lookup be equated with a capability token. A capability token has its own requirements regarding issuance, delegation, lifetime, and revocation; changing how data is presented does not create those properties.

### 3.1. ACLs and user groups

When granting permissions to a group, an ACL does not necessarily list every group member. It records the group principal; at evaluation time, the system determines whether the caller belongs to that group according to an accepted membership source.

```text
ACL(document:d-104):
    group:accounting → read, update_content

Membership:
    user:binh ∈ group:accounting

Result:
    Binh has a path receiving read and update_content on d-104.
```

Therefore, membership changes can alter effective permissions without changing the document’s ACL itself.

If nested groups are supported, the system must define how effective membership is resolved, depth or cycle limits, and data freshness. Never implicitly trust a group list sent by the user in the request.

## 4. Illustrative model: allow-only ACL

To avoid mixing the semantics of multiple platforms, the application example in this article chooses a simple contract:

- The ACL contains only allow grants; there are no deny ACEs.
- There are no public wildcards and no inheritance from parent resources.
- A user receives permissions from their own principal and from verified effective groups.
- Permissions from matching ACEs are combined by union.
- An action is permitted only when the required permissions are granted and all constraints outside the ACL are satisfied.
- If there is no matching grant or reliable decision data cannot be retrieved, no permission is granted.

These rules apply only to this example. Do not use the example’s algorithm as a substitute for an operating system’s ACL algorithm.

### 4.1. Example data

```text
Document tenant:    tenant-a
Document:           document:d-104
Status:             ACTIVE
ACL revision:       17

An:                 user:an, not in group:accounting
Binh:               user:binh, in group:accounting
Chi:                user:chi, not in group:accounting
Dung:               user:dung, no matching grant
```

Document ACL:

| Principal | Granted permissions |
|---|---|
| `user:an` | `read` |
| `group:accounting` | `read`, `update_content` |
| `user:chi` | `read`, `update_content`, `manage_acl`, `delete` |

The users in the example are authenticated, active, and eligible to use `tenant-a`. When any of those assumptions change, the system must not rely solely on the ACL to preserve an allow result.

### 4.2. Effective permission formula

Let `Subjects(u)` be the set of principals matching user `u`, consisting of their own user principal and effective groups. With an allow-only ACL:

```text
Granted(u, resource)
    = union of permission sets of ACEs
      whose principal is in Subjects(u)

Permit(u, action, resource)
    = ContextValid(u, resource)
      AND RequiredPermissions(action) ⊆ Granted(u, resource)
```

The `⊆` symbol requires all necessary permissions to be present in the granted set. If an operation requires both `read` and `export`, having only `read` is insufficient.

Likewise, if an operation has multiple permitted paths according to business rules, the policy must describe that choice separately. Do not arbitrarily change “requires all” to “has at least one permission”.

### 4.3. Default deny

Under the contract above, Dung has no matching ACE and therefore cannot read the document. No explicit deny ACE is needed for Dung.

When the application adds a new action, such as `transfer_owner`, no one receives that permission merely because they already hold another action. Granting a new permission requires an explicit choice expressed in policy or data.

OWASP recommends default deny and checking permissions on every request. These principles help prevent a new API path or an unmatched request from being accidentally permitted. [OWASP, Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)

## 5. How is a request checked?

Conceptual flow when reading a document:

```mermaid
sequenceDiagram
    participant U as User
    participant S as Document service / PEP
    participant I as Identity and membership source
    participant A as ACL store
    participant D as Document store

    U->>S: Read document:d-104
    S->>S: Verify authentication and tenant context
    S->>I: Fetch status and effective principals
    I-->>S: User, groups, and freshness evidence
    S->>A: Fetch ACL for the exact resource
    A-->>S: ACL revision 17
    S->>S: Evaluate read permission
    alt Permitted and valid context
        S->>D: Read the exact evaluated document
        D-->>S: Content
        S-->>U: Permitted content
    else Insufficient permission or decision data error
        S-->>U: Block access per API contract
    end
```

Fetching minimal metadata to identify the resource may occur before the decision is finalized. That metadata is internal data for verification; it does not mean it can immediately be returned to the caller.

An evaluation flow must keep two cases separate: denial due to no grant, and inability to evaluate due to data or dependency errors. Neither opens the read path in this example, but they require distinct operational traces.

An error reading the ACL must not fall back to a default public list. Unloaded membership must not be treated as proof that the user belongs to a privileged group.

### 5.1. Tracing a few outcomes

| Request | Example outcome | Basis |
|---|---|---|
| An reads `d-104` | Allow | Direct `read` grant |
| An edits content of `d-104` | Deny | Lacks `update_content` |
| Binh edits content of `d-104` | Allow | `group:accounting` membership and group grant |
| Binh edits ACL of `d-104` | Deny | Group grant does not include `manage_acl` |
| Chi deletes `d-104` | Has `delete` permission at ACL layer | Still requires business condition and state checks |
| Dung reads `d-104` | Deny | No matching grant |

These results assume only the stated facts and no other grant paths. Holding `delete` permission does not bypass a document retention hold or a mandatory approval workflow.

## 6. Java example of an allow-only ACL evaluation core

The following code illustrates combining permissions from matching ACEs. It is only the core of the chosen application model, not the Windows DACL or Linux ACL algorithm.

Before calling the function, the service must verify the identity, account status, tenant, and resource. The ACL must belong to the exact object being protected; the principal set must come from a verified source. Do not pass a collection received directly from a user request into the function and treat the output as a complete decision.

```java
import java.util.EnumSet;
import java.util.List;
import java.util.Set;

public final class AllowOnlyAcl {
    public enum PrincipalKind {
        USER, GROUP, WORKLOAD
    }

    public enum Permission {
        READ, UPDATE_CONTENT, MANAGE_ACL, DELETE, EXPORT, TRANSFER_OWNER
    }

    public enum Decision {
        PERMIT, DENY, INDETERMINATE
    }

    public record Principal(PrincipalKind kind, String id) {
    }

    public record Entry(Principal principal, Set<Permission> permissions) {
    }

    public static Decision evaluate(
            Set<Principal> verifiedSubjects,
            List<Entry> entries,
            Set<Permission> required) {

        if (verifiedSubjects == null || verifiedSubjects.isEmpty()
                || entries == null || required == null || required.isEmpty()) {
            return Decision.INDETERMINATE;
        }

        if (verifiedSubjects.stream().anyMatch(p -> !valid(p))
                || required.stream().anyMatch(p -> p == null)) {
            return Decision.INDETERMINATE;
        }

        EnumSet<Permission> granted = EnumSet.noneOf(Permission.class);

        for (Entry entry : entries) {
            if (entry == null || !valid(entry.principal())
                    || entry.permissions() == null
                    || entry.permissions().stream().anyMatch(p -> p == null)) {
                return Decision.INDETERMINATE;
            }

            if (verifiedSubjects.contains(entry.principal())) {
                granted.addAll(entry.permissions());
            }
        }

        return granted.containsAll(required)
                ? Decision.PERMIT
                : Decision.DENY;
    }

    private static boolean valid(Principal principal) {
        return principal != null
                && principal.kind() != null
                && principal.id() != null
                && !principal.id().isBlank();
    }
}
```

Key points to read accurately in the code:

- An empty ACL is a valid list and grants no permissions.
- An empty `required` set is treated as invalid input, preventing an action-mapping bug from allowing an empty-set check to succeed automatically.
- All required permissions must exist in the granted set.
- Invalid data produces `INDETERMINATE`, not access.
- Principal kind participates in equality; a user and a group with the same ID string do not collide.

A `record` does not automatically make nested collections immutable. The collecting layer should create immutable snapshots after validating inputs so collections cannot be mutated mid-evaluation.

The function also does not verify whether `verifiedSubjects` truly belongs to the caller. The parameter name states a required precondition; it is not proof that the precondition was enforced.

### 6.1. Multiple permissions can come from multiple ACEs

Suppose an action requires both `READ` and `EXPORT`. A user receives `READ` directly, while their group holds `EXPORT` on the same resource.

In the article’s allow-only model, the union yields both permissions, so the ACL layer permits it. If business rules require both permissions to come from the same grant or a separate approval mechanism, the function above does not express that requirement.

Therefore, you must define the meaning of combination before using a general evaluator. Do not choose an algorithm merely because it yields the expected answer on a few simple examples.

## 7. Storing ACL data and binding it to the exact resource

An illustrative storage structure can separate ACL metadata from grants:

```text
resource_security
    tenant_id
    resource_type
    resource_id
    acl_revision

acl_grant
    tenant_id
    resource_type
    resource_id
    principal_kind
    principal_id
    permission
    granted_by
    granted_at
```

This is a conceptual description, not a migration or a schema for every database.

The combination of tenant, resource type, and ID identifies the scope to check. A grant on `document:d-104` must not apply to a `folder:d-104` merely because the ID portion matches.

Each `acl_grant` row here represents a single permission. A set of permissions can be stored in one ACE instead of one row per permission, provided consistent update and snapshot-read semantics are preserved.

`acl_revision` represents a version of the resource’s ACL. When the grant set changes, the revision must change within an appropriate transaction so readers and writers have a way to detect that data changed.

### 7.1. Do not use ACL data as an authentication source

An ACL record states which principal was granted permissions. It does not prove that the principal is still an active account or that the group still exists.

The service must coordinate with identity lifecycle management. A grant pointing to a disabled user should not reopen access merely because the grant row has not been cleaned up.

When deleting a resource, define how its ACL is handled. If stale data remains and an ID is later reused for a new object, grants from the old object could unintentionally apply to the new object.

### 7.2. Reading a meaningful snapshot

If a reader fetches half the grants before an update and half after an update, it might evaluate a permission set that was never approved as a complete state.

Use snapshot or transaction mechanisms appropriate to the datastore. If the ACL resides in another service, the response contract should identify the resource and revision actually read.

Do not check only the ACL revision if resource state or membership can also alter the outcome. Each data source influencing the decision needs its own freshness and concurrency handling.

## 8. Permission to modify an ACL is an administrative permission

Someone with `manage_acl` is allowed to change who can reach a resource. This is more sensitive than editing an ordinary text field.

Checking only “actor has `manage_acl`” and accepting any permission list sent by the client is insufficient. The system must constrain which permissions the actor may grant, which recipients may receive them, and which resources they apply to.

In the illustrative design, a grant request may have to satisfy:

```text
actor holds ACL management permission on the exact resource
recipient principal is valid within allowed scope
granted permissions lie within the set the actor is authorized to delegate
grant does not violate tenant boundaries or organizational policies
ACL version has not been modified by a concurrent operation
change is recorded with required audit metadata
```

The permissions an actor can use and the permissions an actor can delegate are two different concepts. Having `DELETE` does not necessarily mean being allowed to grant `DELETE` to others; having `MANAGE_ACL` may still restrict the actor to granting only `READ` or `UPDATE_CONTENT` within an assigned scope.

### 8.1. Prevent self-escalation via payload

Consider an API allowing an editor to update document content. If the backend accepts a document object and writes all fields, the client might add:

```json
{
  "title": "Quarterly Report",
  "content": "...",
  "acl": [
    {
      "principal": "user:attacker",
      "permissions": ["read", "manage_acl"]
    }
  ]
}
```

If that same flow updates the ACL without a separate administrative permission check, content-editing permission becomes sharing and privilege-escalation permission.

One design separates content-update endpoints from permission-management endpoints, or keeps a shared endpoint while validating each change against its corresponding action. The core rule is that the ACL field must not pass through a standard data-update path.

### 8.2. Concurrent updates and actor authority

Suppose two administrators both read revision 17. The first revokes a grant and creates revision 18; the second overwrites the entire ACL based on revision 17, accidentally restoring the revoked grant.

Conditional updates based on revision can detect this overwrite. Upon conflict, reload, re-evaluate the actor’s permissions, and construct the change against the updated state.

Checking `manage_acl` early and waiting a long time before writing also introduces a time gap. The actor may have lost administrative permission in the meantime. Under strict requirements, authority verification and the ACL update must be coordinated so they do not rely on expired authority.

When membership lives in another system, a transaction in the ACL database does not automatically lock membership. The design must define an acceptable consistency level rather than assuming all sources share one transaction.

### 8.3. Ownership transfer and losing the last administrator

Removing the last administrative grant can leave a resource with no valid manager. A product may block that action, transfer ownership through a defined workflow, or provide a controlled recovery mechanism.

The recovery mechanism should not be an undocumented “admin is always allowed” condition hidden in code without scope or audit trail. If special administrative or break-glass authority exists, model and govern it as an explicit system privilege.

## 9. ACL inheritance requires an explicit contract

The main example in this article has no inheritance. If parent folders and child documents are added, you must choose how parent permissions affect children.

Two distinct design approaches are:

| Design approach | What happens when the parent ACL changes |
|---|---|
| Copy permissions when creating the child | Copies on the child do not update automatically without a sync process |
| Evaluate inherited permissions from the parent | Child permissions depend on the parent ACL per defined evaluation and consistency rules |

An initial ACL copy is not a dynamic inheritance link. If synchronization is desired, you must manage the source of each entry and how to resolve collisions when a direct entry on the child overlaps an entry sourced from the parent.

For example, a user receives `READ` directly on a document and also inherits `READ` from a folder. When the folder grant is removed, the direct grant should remain. If only a single merged row is stored and deleted when the parent changes, the system may mistakenly revoke the direct permission.

### 9.1. Breaking inheritance, moves, and exceptions

If a document is allowed to break inheritance, define whether that action deletes inherited entries or converts them into direct entries. The two choices lead to different revocation behavior.

When moving a document between two folders, its effective ACL can change even when the document’s direct ACL stays untouched. Moving is an access-affecting operation and requires checking the source, destination, move permission, and transitional state.

There is no universal ACL rule that child entries always override parent entries or that deny always overrides allow. Outcomes depend on the platform, entry source, ordering, and defined combination algorithm.

For a custom application model, publish these rules with concrete conflict examples before allowing users to configure deny entries or inheritance.

## 10. Revocation tied to identity lifecycle

In IAM, permissions are not granted once and kept forever. Users change groups, switch departments, leave the company, or get suspended; workloads may be rotated or have credentials revoked.

In the example ACL:

```text
Binh has READ and UPDATE_CONTENT
    because Binh belongs to group:accounting
    and that group has a grant on d-104.
```

When Binh leaves the group, group-derived permissions must be lost according to the system’s freshness contract. Individual ACLs do not need to be edited if the evaluator uses updated membership.

However, if Binh also holds a direct `READ` grant, removing group membership only revokes the group path. Binh can still read via the direct grant if other constraints remain satisfied.

### 10.1. Revoking one ACE vs. revoking all access

“Delete grant X” is a specific data mutation. “The user no longer has any permission on the resource” is a conclusion across all grant paths.

To confirm the second conclusion, you may need to inspect direct grants, group memberships, inheritance if supported, and other access mechanisms. A direct ACL table alone may not describe all effective permissions.

Even when new access is blocked, modifying an ACL cannot retrieve data the user already downloaded or copied earlier. Governing already-issued data is a separate product requirement.

### 10.2. Tokens and sessions can hold stale evidence

If a group list is embedded in a token at login time, removing a user from a group does not automatically alter already-issued tokens. The system must choose how to handle this: token lifetime, membership re-checks, session management, or suitable revocation mechanisms.

There is no single universal TTL that guarantees instant revocation in all cases. You must account for propagation time from the identity source, token age, membership caches, ACL caches, and decision caches.

For workloads, decommissioned principals must be managed similarly. Do not reuse an old workload ID for a different service and assume all ACLs pointing to that ID are still appropriate.

## 11. Caching and enforcement timing

Caches can exist at multiple layers:

```text
Identity and account status cache
Group membership cache
Resource ACL cache
Decision cache by user, action, and resource
Cached data or generated exports
```

Each cache holds a different kind of data. Refreshing the ACL does not automatically refresh membership, and refreshing decisions does not revoke an already-issued download path if that path has its own access mechanism.

### 11.1. Staleness can compound

Suppose a user is removed from a group at second 0. A membership replica receives the change only at second 30. At second 29, the evaluator still sees the old membership and produces an allow decision cached for another 60 seconds.

Without invalidation or additional checks, that decision could remain in use until nearly second 89. These numbers only illustrate compounding latency, not a recommended configuration.

A cache key containing only the resource ID is also insufficient for user-specific decisions. You must account for identity, action, tenant, ACL version, and other inputs that can alter the outcome.

The solution does not have to concatenate every field into a single key string. You can use revisions, invalidation, bounded staleness, or a combination, but you must not ignore a factor merely because it is hard to update.

### 11.2. Time of check to time of use

At check time, Chi has permission to update content. Before the write executes, an administrator revokes that grant or the document transitions to a locked state.

If the operation still proceeds based on the old snapshot, the system must decide whether that falls within acceptable consistency bounds. For strict actions, bind the check and update with a transaction, version check, or appropriate coordination mechanism.

A condition on the ACL revision can detect that the ACL changed; it cannot detect that membership changed in another service. Likewise, a content version may not reflect that permission was revoked.

### 11.3. Cached data must still be protected

An API serving content from a cache is still a data access path. Do not check the ACL only when reading from the database and skip checking when serving the cached copy.

For resources with different viewers, shared caches must be designed so one user’s content is never returned to another. If using time-limited download URLs, determine whether they continue working after an ACL change and whether that lifetime meets product requirements.

## 12. Windows DACLs and Linux ACLs have platform-specific semantics

The following examples help identify differences when moving from general ACL concepts to concrete platforms. They are not instructions for modifying permissions on a running machine.

### 12.1. Windows DACL: ACE order matters

Windows uses a DACL to hold ACEs allowing or denying permissions to trustees. `AccessCheck` examines ACEs in order and may stop once all requested rights are granted or when a matching deny condition is encountered. Therefore, a DACL cannot be treated as an unordered set of allows and denies. [Microsoft, How AccessCheck Works](https://learn.microsoft.com/en-us/windows/win32/secauthz/how-dacls-control-access-to-an-object)

In particular, “deny always beats all allows in any position” does not fully describe DACL evaluation. When creating or analyzing DACLs, follow Windows ordering and evaluation rules.

Another distinction is between a null DACL and an empty DACL: a null DACL provides no DACL protection and grants access; an empty DACL exists but contains no granting ACEs. Do not use those two states interchangeably or extrapolate them into rules for application ACLs. Implicit rights and system privileges must also be considered when analyzing total access outcomes. [Microsoft, Null DACLs and Empty DACLs](https://learn.microsoft.com/en-us/windows/win32/secauthz/null-dacls-and-empty-dacls)

### 12.2. Linux ACL: mask can limit effective permissions

Linux file ACLs contain entries for owner, named users, owning group, named groups, mask, and other. The mask limits the effective permissions of named users and group entries; it does not limit the owner entry in the same way.

Text representation example:

```text
user::rw-
user:an:rw-
group::r--
mask::r--
other::---
```

Here, named user An is configured with `rw-`, but that entry’s effective permission is constrained by the mask to `r--`. You should not draw conclusions by inspecting only the entry’s own permission string.

Linux also distinguishes an access ACL from a directory’s default ACL used to initialize ACLs on newly created objects. A default ACL is not a dynamic link that automatically updates all existing children when the parent changes. [Linux manual, acl(5)](https://man7.org/linux/man-pages/man5/acl.5.html)

### 12.3. Do not misapply evaluators across systems

The Java function earlier only performs grant union for the illustrative model. It does not handle Windows ACE ordering, Linux masks, or the full access-check rules of those platforms.

If an application needs to ask the operating system whether a principal has file access, it must use the appropriate OS API and security context. Reading a list of entries and running a simple union yourself can yield results that differ from the operating system.

Similarly, a network ACL may use attributes and rule-matching semantics different from an application resource ACL. Before analyzing, identify what kind of system an ACL belongs to and what its evaluation contract is.

## 13. How do ACLs relate to other models?

An ACL describes permissions per resource. It can be part of a system using roles, attributes, or relationships; these representations are not mutually exclusive.

| Approach | Primary focus | Example in a document system |
|---|---|---|
| ACL | Which principal has which permission on a specific resource | An has `READ` on `d-104` |
| RBAC | Permissions organized via roles and role assignments | The Editor role provides a defined permission set |
| ABAC | Policies evaluating attributes and context | Allow reading sensitive documents only when the session meets the required assurance level |
| ReBAC | Permissions derived through relationships between objects | Project members may view project documents per policy |
| DAC | Discretionary authority to decide or transfer access | A subject is granted authority to share a resource within allowed limits |

ACL is not synonymous with DAC. An ACL is a way to represent or enforce permissions; DAC refers to how authority to grant and modify permissions is organized. A platform with ACLs can still enforce mandatory limits that a resource owner cannot override.

Similarly, an ACE targeting a group does not by itself describe full RBAC. You must know how that group is governed, which roles are assigned, what scope permissions hold, and where organizational conditions apply.

A system can combine them:

```text
ACL confirms user or group has READ on the document
AND organizational policy permits using that tenant
AND session policy meets the data’s assurance requirement
AND the resource is still in a servable state
```

When combining, define which conditions are mandatory and which paths are alternatives. Writing everything with `OR` can let an ACL grant accidentally bypass an organizational constraint.

## 14. Enforcement points must protect every data path

Suppose these endpoints exist:

```text
GET    /documents/d-104
PATCH  /documents/d-104/content
PUT    /documents/d-104/acl
DELETE /documents/d-104
GET    /documents/search
POST   /documents/export
```

Each path performs a different action. Checking `READ` on the first endpoint does not protect the ACL-edit, search, or export endpoints.

Illustrative mapping:

| Business path | Required permission or check |
|---|---|
| Read a document | `READ` on the exact document |
| Edit content | `UPDATE_CONTENT` with state conditions |
| Manage sharing | `MANAGE_ACL` and delegation limits |
| Delete document | `DELETE` with business conditions |
| Search | Permission filtering on resources and returned fields |
| Export multiple documents | Export operation permission and scope of participating resources |

### 14.1. A resource ID is not proof of permission

If An has permission to read `d-104`, changing the URL to `d-105` must trigger a permission check on the new resource.

Hard-to-guess UUIDs can reduce identifier guessing, but they do not replace ACL checks. IDs can appear in logs, shared links, or search results.

In multi-tenant systems, the resource and ACL must be fetched by the verified tenant together with resource type and ID. Never check an ACL in tenant A and then load a resource with the same ID in tenant B.

### 14.2. UI and tokens do not replace enforcement points

Hiding a “Delete” or “Share” button keeps the UI clean, but a client can send requests directly. The final decision must be enforced on the side protecting the data.

An OAuth token with an appropriate scope also does not automatically prove permission on every document. Scopes can limit the types of actions a token may be used for; an ACL can still determine which specific objects the subject may access.

When one service calls another, determine whether it acts under a workload identity or on behalf of a user. Using a broadly privileged service account and skipping user checks can cause every request to inherit the service’s permissions.

### 14.3. Listings, metadata, and background jobs

A search request can leak document titles or snippets even when the document-open endpoint is protected. Permissions must apply to published metadata as well, not just complete files.

Pagination and total counts also require a consistent contract. Fetching the full dataset, computing a total, and then filtering a few returned items can leak information about resources the caller is not permitted to see.

Background export jobs need an explicit scope and principal. Permissions at job creation, data reading, and result file download may require separate checks depending on product requirements.

## 15. Auditing and explaining effective permissions

An “access denied” message may suffice for a UI, but not for operations. When disputes or authorization bugs occur, you must know which principal, which action, and which data state the system evaluated.

For the allow-only ACL example, a decision log might contain:

```text
requestId
actorPrincipal
tenantId
resourceType and resourceId
action or requiredPermissions
decision
aclRevision
membershipRevision or suitable observation marker
matchingGrantIds, if permitted to store and retrieve
evaluation timestamp
```

Not every system has a global `membershipRevision`. When absent, record freshness evidence appropriate to the actual data source rather than fabricating a number that misleads readers into assuming a unified snapshot.

ACL change logs should describe the actor, resource, modified grant portion, before/after revisions, and required administrative basis. That distinguishes who granted permission from who used permission.

A `PERMIT` outcome does not prove the business action succeeded. The PEP needs a corresponding execution trace to show whether the document was returned, deleted, or had its ACL modified.

ACL data itself can be sensitive because it reveals group names and sharing relationships. Do not expose the entire ACL to everyone with `READ` unless the product grants permission to view that administrative metadata. Logs must be access-controlled and avoid containing passwords, raw tokens, or unnecessary document content.

## 16. Scenarios for testing an ACL design

This table describes learning expectations for the illustrative contract, not test execution results from a real application:

| Scenario | Expectation |
|---|---|
| Direct `READ` on the resource | Permitted to read when context is valid |
| Only `UPDATE_CONTENT`, no `READ`, and policy defines no implication | Does not implicitly grant `READ` |
| Permission via an effective group | Receives permissions granted to the group on the resource |
| No matching grant | Denied |
| Valid but empty ACL | Grants no permissions |
| Failed to load ACL | Grants no permissions; records dependency error |
| Client sends a privileged group itself | Does not use that data as membership evidence |
| User and group share the same ID string | Principals do not collide |
| Operation requires `READ` and `EXPORT`, user has only `READ` | Denied |
| New action added without mapping `requiredPermissions` | Does not allow via an empty permission set |
| Group revoked while direct grant remains | Direct permission is still evaluated independently |
| Content editor sends an extra `acl` field | Does not modify ACL without corresponding administrative permission |
| Two ACL updates use the same stale revision | Detects conflict, preventing restoration of a revoked grant |
| Account suspended while ACL still holds a grant | Not permitted solely because the grant exists |
| Access same resource ID in a different tenant | Does not apply the wrong ACL |
| Cache download or export path skips permission checks | Must be caught as an integration defect |
| Handling Windows DACLs or Linux masks | Do not substitute the example allow-only evaluator |

A test case must observe both the decision and the actual side effect. If the evaluator returns `DENY` after the controller already sent the content, the system is still broken.

When evaluating an ACL design, start from the concrete resource and action, identify the principal and membership source, read the exact entry-combination algorithm, and trace where the decision is enforced. Then verify who can modify the permission list and how the system revokes access when identity, ACL, or context changes. Those questions turn a grant table into an operable and auditable access control mechanism.
