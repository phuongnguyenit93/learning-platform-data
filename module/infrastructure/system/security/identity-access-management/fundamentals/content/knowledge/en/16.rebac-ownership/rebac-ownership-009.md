# Inherited Permission

## 1. What Is Inherited Permission?

**Inherited permission** is permission on a resource derived from a relationship with another resource under the system's policy. A subject does not necessarily have permissions assigned directly on every object they can access.

For example, Lan is permitted to read the “HR” folder. If policy specifies that child documents inherit read permission from the parent folder, Lan can read a document inside that folder even if the document has no direct grant for Lan.

In ReBAC, the decision can be explained via a relationship path:

```text
Lan has read permission on folder A
Document D has parent folder A
Policy lets read permission of A propagate down to D
=> Lan can read D
```

The deciding factor is **which permissions policy allows propagating over which relationships**. Two resources having a link, sharing a path, or sharing an owner does not automatically cause all permissions to be inherited.

Inherited permissions make it easier to manage access by resource organization, yet also widen the blast radius of permission changes. One change on a folder can affect thousands of documents underneath; moving one document can alter who can read it without editing any direct grant on the document.

After this lesson, learners can:

- Distinguish direct permission, inherited permission, and effective permission.
- Write rules propagating read, edit, and management permissions without conflating ownership.
- Identify remaining access paths after removing one grant.
- Protect parent–child relationship changes and enforce tenant scope limits.
- Handle cycles, data errors, caching, and revocation lag when evaluating permissions.

## 2. Three Concepts to Keep Distinct

### 2.1. Direct Permission: Permission Granted on the Target Object Itself

A direct grant can be represented by a triple:

```text
(user:mai, viewer, document:budget-2026)
```

Mai is assigned the direct viewer relation with the document. If the document changes folders while this grant remains, Mai can continue reading under the application's viewer policy.

### 2.2. Inherited Permission: Permission Arriving Through a Relationship Path

A simple inheritance path consists of two relationships:

```text
(user:lan, viewer, folder:hr)
(folder:hr, parent, document:budget-2026)
```

Here, the second triple uses `(subject, relation, object)` notation: `folder:hr` is the parent of `document:budget-2026`. Equivalently, `parent(document:budget-2026) = folder:hr`.

If the model allows inheriting viewer from parent, Lan's read permission on the document is derived from this path. There is no need to create a direct viewer edge for Lan on every child document.

[OpenFGA's documentation on parent–child objects](https://openfga.dev/docs/modeling/parent-child) illustrates how a user's relationship with a folder affects permissions on documents through a configured model. Both the parent relationship and the derivation rule must be defined; merely creating a containment link is not enough.

### 2.3. Effective Permission: Final Permission After Applying Policy

Effective permission is the result of evaluating permission sources along with mandatory conditions. A simple model might use:

```text
can read document =
    valid identity and tenant conditions
    AND resource state permits
    AND (direct read permission OR inherited read permission)
```

If there are blocking rules, exceptions, or additional authentication requirements, they must also participate in the decision per the defined combination rules.

| Concept | Origin | Can It Change When Parent Changes? |
| --- | --- | --- |
| Direct permission | Grant on the resource itself | Not necessarily, if grant is kept |
| Inherited permission | Relationships with other resources and propagation rules | Yes |
| Effective permission | Full policy, relationships, and active conditions | Yes, even when direct grants do not change |

Failing to find a direct grant is insufficient to conclude the user lacks permission. Conversely, finding one permission-granting path is also insufficient if mandatory conditions of the full policy are unmet.

## 3. A Concrete Parent–Child Inheritance Model

### 3.1. Illustrative Resource Structure

Consider an application storing documents for multiple enterprises. In tenant A, the following tree exists:

```text
folder:hr
└── folder:planning
    ├── document:budget-2026
    └── document:hiring-plan
```

The application uses the following direct relationships:

```text
Lan is viewer of folder:hr
Nam is editor of folder:planning
Mai is direct viewer of document:budget-2026
Huy is direct owner of document:budget-2026
```

Each object has at most one parent; parent must be a folder in the same tenant. The tree has no cycles. These are choices of the example, not universal constraints for every ReBAC system.

### 3.2. Choosing Which Permissions Propagate

The example's policy specifies:

```text
local_read(user, object)
    = owner(user, object)
      OR editor(user, object)
      OR viewer(user, object)

local_edit(user, object)
    = owner(user, object)
      OR editor(user, object)

can_read(user, object)
    = local_read(user, object)
      OR can_read(user, parent(object))

can_edit(user, object)
    = local_edit(user, object)
      OR can_edit(user, parent(object))

can_manage_sharing(user, object)
    = owner(user, object)

can_transfer_ownership(user, object)
    = owner(user, object)
```

If there is no parent, the inheritance branch produces no permission. This is notation for explaining policy; it is not verbatim configuration for every engine.

The formulas above describe permission-granting sources. Account, session, membership, tenant, and resource-state conditions still must be checked in the full policy.

With this choice, read and edit permissions propagate downward. Share-management and ownership-transfer permissions come only from the direct owner of the object under consideration. A parent folder's owner can read or edit child documents under permission-propagation rules, yet does not become the direct owner of child documents.

### 3.3. Results per User

| Subject | Read budget-2026 | Edit budget-2026 | Transfer ownership of budget-2026 |
| --- | --- | --- | --- |
| Lan | Yes, via read permission on hr | No from stated relationships | No |
| Nam | Yes, via editor permission on planning | Yes, via planning | No |
| Mai | Yes, from direct viewer | No from stated relationships | No |
| Huy | Yes, from direct owner | Yes, from direct owner | Yes if other conditions are met |

Permissions from parent to child do not run in the reverse direction automatically. Mai being able to read budget-2026 does not mean Mai can list every document in planning. Nam being able to edit documents in planning likewise does not allow editing folder:hr.

For the UI to show the path, a product may have a separate permission for folder names or navigation. Do not inadvertently grant read access to the entire tree just to display breadcrumbs of a directly shared document.

## 4. Inherited Permission Differs from Copying Permissions

### 4.1. Deriving at Check Time

If the system evaluates from the relationship graph, it only needs to store grants at the parent level and parent links. When adding a new child document, it can receive inherited permissions immediately under the model, without rewriting grants for each user.

When removing Lan's viewer on hr, the inheritance path through hr ceases to be valid for evaluations using updated data. However, Lan might still have another access path or stale cached results; real revocation must examine both.

### 4.2. Copying Grants Down to Child Resources

Another application might copy the parent's ACL onto the child upon resource creation. If those copies become independent grants, removing the grant on the parent does not necessarily delete them. This differs from dynamic inheritance.

If using a precomputed permissions table to accelerate checks, retain provenance and update rules. That table can be a derived replica of policy, but is accurate only when changes to grants, memberships, parents, and models are reflected appropriately.

| Implementation Approach | When Removing Permission at Parent | Key Responsibility |
| --- | --- | --- |
| Derive from relationships at check time | Inheritance path disappears if read data is updated | Data, query, and cache consistency |
| Copy into independent direct grants | Grants on child may remain | Explicitly define copy and revocation behavior |
| Precompute effective permissions | Depends on updating derived data | Track dependencies, versions, and lag |

Never name a one-time copy mechanism “inherit” without explaining the difference. Administrators might assume they revoked at the parent level while permissions at the child remain.

## 5. Multiple Permission Paths, Blocking Rules, and Inheritance Breaks

### 5.1. Removing One Path Is Not Removing All Paths

If Lan is both viewer of hr and direct viewer of budget-2026, removing viewer on hr deletes only one permission source. Lan can still read budget-2026 via the direct grant.

Similarly, permissions can pass through groups:

```text
Lan is a member of team:finance
team:finance can read folder:planning
budget-2026 resides in planning
```

This path combines two forms of derivation: group membership and resource inheritance. Examine both resource grants and group memberships when explaining or revoking permissions.

### 5.2. Absence of Direct Allow Is Not Synonymous with Deny

An empty direct-viewer list only indicates no viewer was directly assigned. It does not block read permissions from parent.

If a private document must sit under a broadly shared folder, the product needs an explicit mechanism, such as:

- Placing the document in a branch with an appropriate sharing scope.
- Providing an inheritance-stopping configuration supported by policy.
- Having user or group blocking rules with a defined combination method.

Never assume a grant on a child always overrides every grant on a parent. Models using union of allow sources generally lack “closer level wins” behavior unless that rule is explicitly added.

### 5.3. Breakpoints Must Attach to Specific Permissions

A policy variant might be written:

```text
can_read(user, object) =
    local_read(user, object)
    OR (object.inheritRead AND can_read(user, parent(object)))
```

When `inheritRead = false`, the read branch from parent is cut at that object. Direct read grants can still operate. Cutting read permission does not automatically cut edit or management permissions if those permissions use different formulas.

Changing inheritance configuration is a policy change with access impact. In a mid-tree stopping model, deeper child objects can also be affected. Do not let every editor modify this flag just because they have content-editing permission.

### 5.4. Allow and Deny Need Combination Rules

If deny exists, specify which object it applies to, which direction it propagates, and what precedence it has. For example, whether a deny on a folder blocks direct grants on child documents is a design decision.

Never inject an arbitrary `if denied then false` check into one portion of a traversal without considering other branches. With multiple policies or multiple parents, combining outcomes must be consistent across the whole model.

The main implementation in this lesson uses a single tree, allow grants, and mandatory conditions; it does not yet implement deny or inheritance-break configurations. Those features must be modeled and tested separately when added.

## 6. Tenant Boundaries and Structural Validity

### 6.1. Parent Is Security-Sensitive Data

An editor might try changing a document's `parentId` to move it into a folder they manage. If the backend treats parent merely as descriptive metadata, this operation can create an unintended new permission-granting path.

The parent relationship must be managed through an authorized workflow. Do not let a title-editing API automatically update parent from JSON due to overly broad DTO mapping.

Changing parent can also expose the document to a new group of people. Hence, content-editing permission does not necessarily include permission to move resources or change sharing scope.

### 6.2. Do Not Propagate Permissions Across Tenants Outside Policy

In the example, every parent edge must connect two objects in the same tenant. When reading a document in tenant A, the system must not follow a parent in tenant B and use B's permissions to allow access in A.

This constraint must be checked when writing relationships and guarded on the evaluation path. If structural data is corrupted, the backend must not pick a broader-permission branch to continue.

Cross-tenant sharing, if supported, is a separate business workflow. It requires specific relationships, receiving subjects, organizational conditions, and permissions; never use an invalid parent edge to create implicit sharing behavior.

### 6.3. Trees, Multi-Parent Graphs, and Cycles

A tree has at most one parent per object. A graph may permit multiple parents, in which case a combination rule must be chosen: permissions from any parent, from all parents, or from different relationship types.

In a model using union, a single valid path can grant permission. Yet mandatory conditions like tenant, account status, or a global blocking rule still must hold. Multiple parents do not make overall policy safety conditions optional.

Cycles such as `A -> B -> C -> A` can cause naive traversals to loop infinitely. The system should check on write, track nodes on the traversal path, and enforce evaluation resource limits. If depth limits are used, hitting the limit is never proof the user is permitted.

In multi-branch graphs, a misused visited set can skip valid paths. Distinguish cycle detection on the current traversal path from memoizing computed results; if memoization is used, the key must reflect subject, permission, object, and relevant snapshot/policy.

## 7. Java Example: Computing Read and Edit Permissions on a Tree

### 7.1. Scope of the Example

The code below implements the single-parent model and union of allow sources from section 3. Beyond checking identity and membership, the example adopts an additional rule: the target resource and every ancestor on the path to the root must be active, belong to the same tenant, and have valid structure.

The application supplies a consistent relationship snapshot from an authoritative source. The snapshot must include the ancestor chain to check, even when the user has not been separately granted permission to list those folders. The backend reading structure to evaluate permissions does not mean it may return that entire structure to the caller.

`Context` is internal data from the authentication and membership-check layer; do not accept its Boolean fields from the request body. The example does not support nested groups, multiple parents, deny, or inheritance breakpoints.

```java
import java.util.HashSet;
import java.util.Map;
import java.util.Set;

public final class InheritedPermissionPolicy {
    private static final int MAX_PATH_NODES = 64;

    public enum Kind { FOLDER, DOCUMENT }
    public enum Permission { READ, EDIT }
    public enum Decision { ALLOW, DENY, INDETERMINATE }

    public record Context(
            String subjectId,
            String tenantId,
            boolean authenticated,
            boolean accountActive,
            boolean sessionActive,
            boolean membershipActive) {
    }

    public record Node(
            String id,
            Kind kind,
            String tenantId,
            String parentId,
            String ownerId,
            boolean active,
            Set<String> editors,
            Set<String> viewers) {
        public Node {
            editors = Set.copyOf(editors);
            viewers = Set.copyOf(viewers);
        }
    }

    public record Snapshot(Map<String, Node> nodes) {
        public Snapshot {
            nodes = Map.copyOf(nodes);
        }
    }

    public static Decision check(
            Context context, Snapshot snapshot,
            String targetId, Permission permission) {
        if (context == null || snapshot == null || permission == null
                || blank(targetId) || blank(context.subjectId())
                || blank(context.tenantId())) {
            return Decision.INDETERMINATE;
        }

        if (!context.authenticated() || !context.accountActive()
                || !context.sessionActive() || !context.membershipActive()) {
            return Decision.DENY;
        }

        Set<String> path = new HashSet<>();
        String currentId = targetId;
        boolean granted = false;

        for (int depth = 0; depth < MAX_PATH_NODES; depth++) {
            if (!path.add(currentId)) {
                return Decision.INDETERMINATE;
            }

            Node node = snapshot.nodes().get(currentId);
            if (node == null || !currentId.equals(node.id())
                    || node.kind() == null || blank(node.tenantId())
                    || blank(node.ownerId())) {
                return Decision.INDETERMINATE;
            }

            if (!context.tenantId().equals(node.tenantId()) || !node.active()) {
                return Decision.DENY;
            }

            if (depth > 0 && node.kind() != Kind.FOLDER) {
                return Decision.INDETERMINATE;
            }

            boolean localEdit = context.subjectId().equals(node.ownerId())
                    || node.editors().contains(context.subjectId());
            boolean localRead = localEdit
                    || node.viewers().contains(context.subjectId());

            granted |= permission == Permission.READ ? localRead : localEdit;

            if (node.parentId() == null) {
                return granted ? Decision.ALLOW : Decision.DENY;
            }
            if (blank(node.parentId())) {
                return Decision.INDETERMINATE;
            }
            currentId = node.parentId();
        }

        return Decision.INDETERMINATE;
    }

    private static boolean blank(String value) {
        return value == null || value.isBlank();
    }
}
```

### 7.2. Why Not Return Allow Immediately Upon Finding One Grant?

The `granted` variable records that a permission-granting source was found, yet the function keeps checking the ancestor chain. This is a conservative choice of the example because the model requires the entire chain to be structurally valid, same-tenant, and active.

If a parent is missing, has a cycle, or exceeds the limit, the function returns `INDETERMINATE` even when a direct grant was already found. With this rule, corrupted structural data is not used to grant permissions. This is not the only evaluation rule across all engines: another model might allow once an independent allow branch is proven and all related mandatory conditions pass.

The enforcement point executes the operation only when receiving `ALLOW`. `DENY` indicates the evaluated conditions disallow it; `INDETERMINATE` indicates valid evaluation could not complete. Never turn a parent-read error or snapshot-construction error into an empty permission list or allow by default.

The limit 64 is the maximum number of nodes on the checked path, including the target object. It serves only as an example. A 64-node path rooted at the last node can still complete evaluation; needing to step to a 65th node yields indeterminate. Limits must suit the valid structures the product commits to supporting.

`Set.copyOf` and `Map.copyOf` prevent mutating snapshot collections after construction. They do not prove the data was read from a consistent database version. The system still needs snapshots, versions, or transactions at the data-providing layer.

If invalid collection data causes record construction to fail, the caller must block the authorization-dependent operation and handle the error; never catch the exception and default to returning allow.

### 7.3. Complexity and Scaling Scope

With a single-parent tree and average constant-time map lookup, checking traverses at most the number of nodes in the ancestor chain. The `path` set also grows with chain length. This is an easily observable illustration, not a general-purpose permission engine.

When moving to multiple parents or nested groups, branch counts can grow. Bound total work, detect cycles properly, and reuse computed results within the same snapshot. Never scale code via unbounded recursion or by assuming errors in one branch can always be ignored.

## 8. Changing Parent or Moving Resources Is a Permission Change

### 8.1. The Accessible User Set Can Change While Direct Grants Stay Intact

Suppose budget-2026 is moved from planning to a company-wide folder. The destination folder's read policy can make the document visible to all employees even though the document's direct viewer list has not changed.

Conversely, moving a document into a more restricted branch can revoke inherited paths from the old location. However, direct grants or other groups may still preserve access.

Therefore, a move API must separately check permission at the source, permission to place the resource in the destination, and permission to change access scope under product policy. Someone permitted only to view the destination folder is not necessarily allowed to bring sensitive documents into it.

### 8.2. Conditions to Check When Moving

A workflow in the example application might include:

1. Authenticate caller, tenant, and permission to move the source object.
2. Verify destination folder exists, has the right type, is in the same tenant, and accepts the resource.
3. Verify the move creates no cycle and does not exceed supported structure.
4. Evaluate permission-scope changes under the product's sharing rules.
5. Update parent with version conditions and required constraints.
6. Record audits, update derived data, and handle related caches.

If moving an entire folder, deeper child resources are also affected by the new inheritance path. Do not compare only the permissions of the moved folder itself.

### 8.3. Concurrent Updates and Limits of Version Checks

The backend can bind an object's parent change to the checked version:

```sql
UPDATE resource
SET parent_id = :authorized_destination_id,
    structure_version = structure_version + 1
WHERE tenant_id = :authorized_tenant_id
  AND id = :resource_id
  AND structure_version = :expected_structure_version;
```

If exactly one row is not updated, do not consider the move successful. This SQL protects only against conflicts on the updated object; it does not replace source/destination permission checks and whole-structure validity.

For example, two concurrent transactions placing A under B and B under A can both see an initially cycle-free structure. Comparing A's and B's individual versions still may not prevent a cyclic outcome if both operations commit.

To preserve tree-wide invariants, use transactions, locking, or serialization suited to related structural changes. When data resides across multiple services, explicitly design the coordinator and protection during out-of-sync intervals.

Similarly, a decision allowing document editing at time T1 may rely on the old parent. If parent changes at T2 before content is written, the system needs mechanisms ensuring the operation remains authorized under committed consistency. Checking permission once in the UI does not address this change.

## 9. Revocation, Caching, and Consistency

### 9.1. Dependency Scope Is Broader Than the Target Resource

A decision to read a document can depend on grants at the root folder, group memberships, and multi-level parent paths. Caching keyed solely by `(user, document)` can keep a stale conclusion after any dependency changes.

Events that can invalidate an old result include:

- Removing or granting permissions at any affecting ancestor.
- Membership changes in groups participating in permission paths.
- Changing the parent of the document or an ancestor.
- Changing inheritance breakpoints or combination rules.
- Changing the permission model or tenant, account, or session status.
- Changing resource state if state participates in policy.

Bumping only the target document's version on content edits does not reflect a parent folder grant having just been revoked. Track or represent relevant permission dependencies.

### 9.2. Ways to Manage Derived Data

Consider the following designs depending on scale and requirements:

| Approach | Points to Control |
| --- | --- |
| Evaluate on relationship source with suitable consistency | Query cost and the state the source truly guarantees |
| Cache with dependencies and invalidation | Impact from ancestors, groups, and model changes |
| Use a shared authorization revision per scope | Broad cache churn, potential hot spots |
| Precompute permissions or transitive closure | Updates when structure or grants change, revocation lag |
| Short TTL plus extra check for sensitive actions | TTL still permits a window of stale permissions |

A revision is meaningful only if every relevant change updates it and execution paths check it properly. Putting a version number into a cache key does not create consistency on its own.

[OpenFGA's query consistency documentation](https://openfga.dev/docs/interacting/consistency) distinguishes queries that may use caches from an option bypassing the engine's cache. When integrating a specific product, understand the actual guarantees of each read mode; an engine option does not automatically invalidate HTTP caches or application-owned caches.

### 9.3. Revocation Requires Explicit Bounds

If an administrator removes read permission on a folder, the product needs to know when documents underneath stop allowing access along that path. “Grant deleted in database” and “all endpoints stopped using stale permissions” are two different milestones in distributed systems.

Transactional outbox can ensure changes and sync events do not split due to post-commit failures. However, outbox does not make all replicas and caches update atomically. Handle lag, duplicate events, out-of-order events, and consumer failures.

For operations with strict revocation commitments, query the authoritative source or a version milestone the system genuinely supports rather than waiting for TTL. Solutions must cover every relevant endpoint, not just the detail page.

Cached deny results must also update when new permissions are granted. Otherwise, users can stay blocked even when current policy and relationships permit access. Errors reading structure should be distinguished from a fully evaluated deny.

### 9.4. Downloads, Search, and Background Tasks

Someone stripped of inherited permission might still hold an issued download URL. Understand whether that URL checks permissions at use time or carries its own authority during its validity window. Changing grants does not automatically revoke every previously issued mechanism.

Search, result counts, and document names can also disclose data. Filtering permissions only on the detail page is insufficient if a list API returns full metadata of unauthorized documents.

For background export tasks, a decision at request-receipt time can become stale by generation or delivery time. Specify re-evaluation points or time- and scope-bounded delegation mechanisms, along with behavior when source permissions are revoked.

Access permissions should be checked at the backend for every relevant request. This is also the recommendation of the [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html#validate-the-permissions-on-every-request).

## 10. Explaining Decisions and Managing Exceptions

### 10.1. Recording the Trace of a Permission-Granting Path

When an administrator asks why Lan can read a document, answering “allowed=true” is usually not enough. A helpful trace can show:

```text
subject: user:lan
permission: read
target: document:budget-2026
source: inherited
path:
  document:budget-2026 -> folder:planning -> folder:hr
grant:
  user:lan viewer folder:hr
policyVersion: document-access-v5
authorizationRevision: rev-481
```

This is illustrative data, not a standard response across all engines. If multiple permission paths exist, one explanation path found does not prove it is the only path. Confirming complete revocation requires evaluating other paths permitted by policy.

Path details, folder names, and memberships can be sensitive. Permission-explanation APIs must be controlled; someone not permitted to read a parent folder should not learn the entire organizational structure from a debug endpoint.

### 10.2. Auditing Relationship and Policy Changes

When grants or parents change, record actor, tenant, objects, old/new relationships, versions, reason, and commit outcome. For large changes, know the blast radius for investigation and recovery when needed.

Access-decision audits differ from policy-change audits. A read-allow record cannot replace the history of who shared a folder; a grant-removal record also does not prove endpoints already use new data.

There is no need to log tokens, session secrets, or full document content. Stored data must suffice for traceability, with appropriate retention and access controls.

### 10.3. Controlling the Number of Exceptions

Inheritance reduces the number of grants to manage. If every child document accumulates many stop rules, denies, and individual grants, administrators can find effective permissions hard to predict.

When exceptions proliferate, revisit resource organization or sharing boundaries. Grouping documents by stable access scopes is usually easier to manage than a tree whose structure serves navigation only and is misappropriated as an awkward permission model.

## 11. Common Design Mistakes

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Assuming having a parent inherits all permissions | Administrative rights spread unintentionally | Explicitly define propagated permissions |
| Treating inherited editor from parent as child ownership | Editors can transfer owner or share wrongly | Separate direct owner relation from derived permissions |
| Removing direct grant and concluding all access is gone | Misses inherited or group paths | Evaluate effective permissions and remaining paths |
| Using an empty allow list to represent deny | Permissions from parent can still allow | Model explicit breakpoints or denies |
| Letting editors change `parentId` via content API | Creates or alters permission paths | Dedicated permission for structural changes |
| Checking new parent is same-tenant only on creation | Updates can cross boundaries | Enforce on all write paths and guard evaluation |
| Failing to detect cycles or bound work | Infinite loops, resource exhaustion | Validate structure and fail safely when unevaluable |
| Caching keyed solely on document version | Misses permission changes on ancestors | Track permission dependencies or suitable revisions |
| Copying ACLs while describing it as dynamic inheritance | Revoking on parent fails to revoke copies | State true behavior and manage derived data |
| Protecting detail view while skipping download or list | Callers reach data via other paths | Enforce permissions on every execution path |

## 12. Testing and Applied Exercises

### 12.1. Test Matrix for the Illustrative Model

| Case | Expected Outcome |
| --- | --- |
| Lan is viewer of hr, no direct grant on budget-2026 | Allowed to read via inheritance when other conditions pass |
| Lan is only viewer of hr and requests editing document | Not allowed to edit from that permission source |
| Nam is editor of planning | Allowed to read and edit child documents per model |
| Mai has direct viewer on budget-2026 | Allowed to read document, not sibling documents |
| Huy is owner of budget-2026 | Has document owner permissions, not planning owner |
| User has permission on child but not parent | Does not automatically list entire parent |
| Remove viewer on hr while keeping direct viewer on document | Read permission via direct grant remains |
| Remove all relevant permission-granting paths | Disallowed once permission data updates per commitment |
| Parent belongs to another tenant | Path never used to grant permissions |
| Parent missing from snapshot when expected | Evaluation fails to complete; never grant on data error |
| Parent is document in model allowing folder parent only | Invalid structure |
| Parent chain contains a cycle | Does not loop infinitely; never returns allow on cycle |
| 64-node path with root at final node in Java example | Evaluation can complete |
| Path needing 65th node in Java example | Indeterminate due to limit; operation disallowed |
| Direct grant exists while ancestor is deactivated | Blocked under Java example's full-chain rule |
| Account or session is deactivated | Disallowed despite inherited grant |
| Document moved to a broadly shared folder | Effective permission set updates per new path |
| Two concurrent parent-change operations could form a cycle | Structural invariant protected at commit |
| Remove parent grant while cache holds allow | Must not violate system revocation commitment |
| Add new grant while cache holds deny | Must not stay blocked past defined update limit |

If implementing inheritance breakpoints, denies, or multiple parents, add combination test cases matching the new model. Never use results of a simpler model to infer behavior of unimplemented features.

Integration tests must invoke endpoints directly with varied resource identifiers rather than only simulating UI clicks. Also test relationship-source failures and synchronization windows after granting or revoking.

### 12.2. Sensitive Folder Design Exercise

In a workspace, folder:company is shared with all employees. Folder:finance sits underneath and contains two documents: budget-summary can be read broadly, while salary-detail is restricted to the payroll group. Additionally, an external auditor outside the group needs to read salary-detail directly for a limited time.

Design the model and answer:

1. Where do you place the inheritance boundary so salary-detail does not open to all employees?
2. Is the auditor's grant direct or inherited, and where is expiration enforced?
3. Can someone permitted to edit salary-detail move it into company? Which permission decides?
4. If the payroll group is removed from finance, which read paths to salary-detail might still remain?
5. When changing parent or revoking grants, which caches and background tasks need permission re-evaluation?
6. What decision-explanation data suffices for administrators without exposing org structure to unauthorized users?

A consistent design must clarify propagation direction, propagated permissions, breakpoints, and combination rules. When those are expressed as a testable model, inherited permissions help manage access by resource structure while preserving scope and least privilege.
