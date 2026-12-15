# Parent-Child Resource

## 1. Parent–Child Relationships in Resource Authorization

**Parent–child resource** is a way of modeling a resource located within the management scope of another resource. In ReBAC, the relationship between two objects can become a path for deriving access permissions: a user with permissions on a parent resource may gain certain permissions on child resources if policy defines it that way.

For example, a collaboration system has the structure:

```text
project:p-7
└── folder:f-21
    ├── document:d-104
    └── document:d-105
```

A user granted permission to view the project may be permitted to view documents inside it. However, that does not automatically give them permission to edit documents, delete folders, or move documents to another project.

The key point is to separate two ideas:

- **Structural relationship:** the document has a parent folder; the folder has a parent project.
- **Authorization rule:** which permissions on the parent are used to derive which permissions on the child.

An edge named `parent` represents only a relationship fact. It does not carry built-in semantics of “inherit all permissions”. The system must define derivations in the authorization model. OpenFGA describes parent-child as a form of object-to-object relationship combined with a model so that permissions on one object affect another. [OpenFGA, Parent-Child Objects](https://openfga.dev/docs/modeling/parent-child)

This lesson places parent–child relationships in an IAM foundation: authenticated identity, per-resource permissions, ownership, least privilege, and grant/revocation lifecycles. The examples are illustrative design rules, not default behavior of every ReBAC product.

## 2. One Structural Relationship, Multiple Policy Choices

Suppose An is a viewer of project `p-7`; Bình is the owner of folder `f-21`; Chi is the owner of document `d-104`.

```text
An   --viewer--> project:p-7
Bình --owner---> folder:f-21
Chi  --owner---> document:d-104

document:d-104 --parent--> folder:f-21
folder:f-21    --parent--> project:p-7
```

In the representation above, the `parent` arrow goes from child to parent: from document find the parent folder, then from folder find the parent project. In user interfaces, trees are often drawn top-down from parent to child. The two drawings do not conflict; they serve two different reading directions.

State the edge-direction convention before writing tuples or explaining results. Swapping the object and subject of a tuple by mistake can result in data that creates no expected permission path, or creates an entirely different path.

### 2.1. End-to-End Policy of This Lesson

We choose the following rules for analysis:

| Resource | View Permission | Content Edit Permission | Create Child Resource Permission |
|---|---|---|---|
| Project | Direct owner or viewer | Out of example scope | Owner can create folders |
| Folder | Direct owner, direct viewer, or anyone who can view parent project | Out of example scope | Owner can create documents |
| Document | Direct owner, editor, viewer, or anyone who can view parent folder | Direct owner or editor | No child resources in example |

In addition, the document's direct owner may request moving the document. Moving also requires permissions on the source folder and destination folder; a later section analyzes this condition.

Under that choice, An can view `d-104` thanks to project view permission. An cannot edit `d-104` because no inheritance path for edit permission is defined.

Bình can view `d-104` as owner of the parent folder. Bình does not automatically become owner of the document. Chi remains the document's direct owner and has permission to edit the document per policy.

### 2.2. Ownership and Containment Are Two Different Relationships

`document --parent--> folder` states which container the document belongs to. `document --owner--> user` states who holds the direct owner role under the application's model.

These two relationships answer two different questions. Moving a document to another folder does not necessarily change owner; changing owner does not necessarily change the parent folder.

If a product wants the project owner to administer all child resources, derived administrative permissions must be defined explicitly. Do not redefine every owner relationship to mean “direct owner or any ancestor administrator” while still using that same name in the ownership-transfer UI.

One way to keep semantics clear is to separate direct `owner` from computed permissions like `can_manage`, `can_view`, or `can_edit`. When investigating who can access, the system can explain both direct paths and parent paths without conflating them.

## 3. Inherited Permissions Follow Specific Actions

An abstract description of document view permission in the example:

```text
View(document)
    = DirectOwner(document)
      ∪ DirectEditor(document)
      ∪ DirectViewer(document)
      ∪ View(ParentFolder(document))

View(folder)
    = DirectOwner(folder)
      ∪ DirectViewer(folder)
      ∪ View(ParentProject(folder))
```

The symbol `∪` denotes set union of subjects. If a user appears in at least one permitted set, they belong to the set allowed to view under this formula.

Edit permission is defined separately:

```text
Edit(document)
    = DirectOwner(document)
      ∪ DirectEditor(document)
```

There is no `Edit(parent)` in the expression, so edit permission does not propagate down from parent to child. This is an intentional choice so broad view access does not turn into the ability to alter all content.

ReBAC engines have their own ways of expressing relation traversal and set combination. For example, SpiceDB has an arrow operator to traverse from a relation on an object to a permission on the related object. Do not copy syntax across engines and assume identical semantics. [SpiceDB, Schema Language Reference](https://authzed.com/docs/spicedb/concepts/schema)

### 3.1. Having Permission on a Child Does Not Imply Permission on the Parent

If Dũng is granted direct viewer on `document:d-104`, the formula above allows Dũng to view that document. It does not allow Dũng to view `folder:f-21`, `project:p-7`, or document `d-105`.

A product may allow a user to open a document shared via link without listing the folder containing it. In that case, breadcrumbs must be designed not to leak restricted folder or project names.

If minimal navigation permission on a parent is needed, model a separate action such as `can_discover` or `can_traverse`. Never use permission to view one document to derive permission to list all sibling resources.

### 3.2. Editing a Child Does Not Mean Changing the Permission-Granting Path

A document editor can edit content per the example. If an editor could arbitrarily change `parent`, they could move a sensitive document into a folder with a broader set of viewers.

Thus, changing parent is an administrative operation with authorization impact. Content edit permission, sharing permission, ownership transfer permission, and move permission must be distinguished when product requirements differ.

This example allows only the document owner to request a move, while also requiring control permissions on source and destination containers. Another product might use a dedicated administrative role, but structural modification permissions should never arise implicitly from a content update endpoint.

## 4. The Resource Tree Is Not Identical to the Authorization Graph

The project–folder–document structure in the example is a tree: each child resource has at most one active structural parent. Yet the authorization graph also contains relationships with users and may include groups, organizations, or other sharing relationships.

```mermaid
flowchart LR
    An["user:an"] -->|viewer| P["project:p-7"]
    Binh["user:binh"] -->|owner| F["folder:f-21"]
    Chi["user:chi"] -->|owner| D["document:d-104"]
    D -->|parent| F
    F -->|parent| P
```

When checking whether An can view the document, the system does not look only at the document's direct owner. It evaluates the view permission expression and traverses the declared parent relationships.

### 4.1. Storage, Display, and Authorization Hierarchies Can Differ

A document may have multiple tags, appear in multiple collections, or have shortcuts in multiple folders. Not every such display relationship should become a permission-granting `parent` edge.

If placing a document into a public collection also causes the document to receive view permissions from the collection, a UI organization action has become a data-sharing action. This is right only when the product intentionally chooses those semantics.

Relationships can be separated:

```text
parent          Structural container affecting authorization
tagged_with     Classification tag, does not grant permission automatically
shortcut_to     Navigation link, does not grant target permissions automatically
related_to      Business link, does not grant permission automatically
```

A relation name is just a name. What decides behavior is still which permission references that relation in policy.

### 4.2. One Parent or Multiple Parents?

If a document has two parents and view permission uses union, satisfying either parent allows the user to view the document.

```text
document:d-104 --parent--> folder:restricted
document:d-104 --parent--> folder:general

View(d-104)
    contains View(restricted) ∪ View(general)
```

Adding an edge to `folder:general` can widen permissions even though the edge to the restricted folder remains. A user lacking permission on one parent does not automatically act as a veto over permissions received from another parent.

If business rules require “satisfy all scopes”, an intersection condition or corresponding constraint must be designed per engine semantics. That is a different policy, not a natural consequence of adding multiple parents.

In this lesson, the application chooses at most one parent per document and one parent project per folder. This constraint simplifies move operations and permission explanations, but must be enforced on the data-write path.

## 5. Invariants to Maintain for Parent–Child Structures

An authorization model typically describes which object types can participate in a relation and how permissions are computed. Data requirements like “exactly one parent”, “parent exists”, or “same tenant” must be defined and controlled additionally according to system capabilities.

For this example, the invariants are:

| Invariant | Meaning |
|---|---|
| Correct parent type | Documents have only folder parents; folders have only project parents |
| One active structural parent | Two unintended containment paths cannot coexist |
| Parent exists and is active | Do not grant permissions via deleted or partially created containers |
| Same tenant boundary | Do not link resources of two tenants with a permission-granting path |
| No structural cycles | If extended to nested folders, never let a folder become its own ancestor |
| Authorized relationship writes | Only services and users with corresponding admin permissions may modify edges |
| Identifiers not misused across reuse | Old relationships never accidentally attach to a new object given the same ID |

A foreign key in a business database can help enforce existence in that database. It does not automatically guarantee the relationship graph in another service has been updated synchronously.

Similarly, declaring `parent: [folder]` in the model restricts only the subject types assignable to the relation; do not infer it guarantees exactly one parent tuple or a same-tenant folder. Read the engine's contract and enforce the remaining invariants in the resource management service.

## 6. Illustrative Model with OpenFGA

The following model uses OpenFGA's DSL, declaring schema 1.1 and three resource tiers. It describes the example's permission-granting paths; it does not include checks for account status, tenant, or object availability.

```text
model
  schema 1.1

type user

type project
  relations
    define owner: [user]
    define viewer: [user]
    define can_view: owner or viewer
    define can_create_folder: owner

type folder
  relations
    define parent: [project]
    define owner: [user]
    define viewer: [user]
    define can_view: owner or viewer or can_view from parent
    define can_create_document: owner
    define can_attach_document: owner
    define can_detach_document: owner

type document
  relations
    define parent: [folder]
    define owner: [user]
    define editor: [user]
    define viewer: [user]
    define can_view: owner or editor or viewer or can_view from parent
    define can_edit: owner or editor
    define can_delete: owner
    define can_move: owner
```

Here, `can_view from parent` on document means finding the folders directly assigned to the parent relation and then using `can_view` of those folders. A folder's `can_view` can in turn be derived from its parent project. This is a mechanism referencing permissions on related objects, not copying parent viewers onto every child. [OpenFGA, Parent-Child Objects](https://openfga.dev/docs/modeling/parent-child)

### 6.1. Concrete Relationship Facts

The table below uses the `user`, `relation`, `object` field names of relationship tuples. In a relationship between two resources, the `user` field can hold another object's identifier; it does not mean that object is a human.

| user | relation | object |
|---|---|---|
| `user:an` | `viewer` | `project:p-7` |
| `project:p-7` | `parent` | `folder:f-21` |
| `user:binh` | `owner` | `folder:f-21` |
| `folder:f-21` | `parent` | `document:d-104` |
| `user:chi` | `owner` | `document:d-104` |
| `user:dung` | `viewer` | `document:d-104` |
| `folder:f-21` | `parent` | `document:d-105` |
| `user:lan` | `owner` | `document:d-105` |

Read the fourth row: folder `f-21` is the parent of document `d-104`. Swapping `user` and `object` no longer represents the same fact.

The tuples here assign direct roles like `owner` or `viewer`, or assign the structural `parent` relationship. The application checks computed permissions such as `can_view`; it does not need to write a separate `can_view` tuple for every user on every document.

### 6.2. Tracing a Decision

To know whether An can view `document:d-104`:

```text
can_view(user:an, document:d-104)
  → no matching direct owner/editor/viewer
  → document:d-104 has parent folder:f-21
  → evaluate can_view(user:an, folder:f-21)
      → no matching direct owner/viewer
      → folder:f-21 has parent project:p-7
      → evaluate can_view(user:an, project:p-7)
          → user:an is direct viewer
  → valid permission-granting path exists
```

To know whether An can edit `d-104`, the system uses `can_edit`. That expression checks only direct owner or editor. The path through folder and project is not referenced, so it grants no edit permission.

From the same set of facts, expected results at the model layer are:

| Subject | Check | Expected Result | Basis |
|---|---|---|---|
| An | View `d-104` | Allow | Viewer of ancestor project |
| An | Edit `d-104` | Deny | No direct owner/editor |
| Bình | View `d-104` | Allow | Owner of parent folder |
| Bình | Edit `d-104` | Deny | Folder owner is not in document edit expression |
| Chi | Edit `d-104` | Allow | Direct owner |
| Dũng | View `d-104` | Allow | Direct viewer |
| Dũng | View `f-21` | Deny | Child permissions do not propagate up to parent |
| Dũng | View `d-105` | Deny | No permission path to sibling document |

These results assume no tuples exist other than the illustrative facts. They are educational predictions of the model, not test reports from running an authorization server.

### 6.3. The Model Is Not Yet the Whole Application Decision

In this lesson's multi-tenant platform, the final decision can be organized as follows:

```text
allow =
    identity is authenticated
    AND account is active
    AND subject is eligible to use the request's tenant
    AND resource exists and is active
    AND parent–child path lies within valid tenant boundaries
    AND can_<action> check on the resource is permitted
```

These are the example's conditions. Part of them may be placed in the ReBAC model or evaluated in another policy layer, provided every access path enforces them completely and relies on authoritative data.

OpenFGA provides guidance on using intersection to require multiple permission paths simultaneously, such as both being an organization member and having document permission. Having a direct permission path does not have to bypass all organization constraints if the model is defined with appropriate intersection. [OpenFGA, Multiple Restrictions](https://openfga.dev/docs/modeling/multiple-restrictions)

If the product supports external guest users outside the tenant, guest permissions and scopes must be defined separately. Do not loosely alter the tenant check to “anyone with a tuple can enter any tenant”.

## 7. Creating Child Resources: Check the Container First

Before a document exists, there is no complete document object on which to check creation permission. Create permissions are typically attached to the target container and the type of resource being created.

In the example:

```text
Request: create new document in folder:f-21

Checks:
    actor is eligible to use the tenant
    folder:f-21 exists and is active
    actor has can_create_document on folder:f-21

Then:
    generate document identifier
    assign backend-determined parent
    assign initial owner per product rules
    move document to servable state once data and permissions are ready
```

Folder view permission does not include document creation permission in the model. Thus, An can view the folder via the project but cannot create documents in the folder.

A dangerous API pattern is accepting a raw tuple set from the client:

```json
{
  "documentId": "d-new",
  "parent": "folder:anywhere",
  "owner": "user:whoever",
  "viewer": ["user:someone"]
}
```

These fields have authorization impact. The backend must check permission for each permitted change, construct the relationship facts itself, and constrain values to the verified context. Document creation permission does not implicitly allow designating any owner or sharing with any subject.

When business data and the permission graph live in two different stores, creating the data record and publishing it immediately before writing permissions can produce inconsistent states. One design keeps the resource in an unpublished state, writes and confirms relationships, and only then makes it servable via a retryable workflow.

This is an implementation choice, not an automatic guarantee of ReBAC. The system still needs step-by-step error handling, idempotent writes, and cleanup of incomplete resources.

## 8. Moving a Resource Is an Access Permission Change

Suppose document `d-104` is moved from `folder:f-21` to `folder:f-90`. The new folder belongs to a different project within the same tenant.

Before the move:

```text
project:p-7
└── folder:f-21
    └── document:d-104

project:p-9
└── folder:f-90
```

After the move:

```text
project:p-7
└── folder:f-21

project:p-9
└── folder:f-90
    └── document:d-104
```

If An only had viewer on `p-7`, the permission path via the old parent ceases to exist once the change takes effect. Users with view permission on `p-9` can receive view permission on `d-104` via the new parent.

This changes the set of people able to reach the content. Moving is not merely updating display location in the UI.

### 8.1. Check Resource, Source, and Destination

Under the illustrative policy:

```text
can_move_document =
    can_move(actor, document)
    AND can_detach_document(actor, source_folder)
    AND can_attach_document(actor, destination_folder)
    AND same tenant and valid resource types
    AND resource is not locked by business workflow
```

If Chi is only the document owner, `can_move` on the document is satisfied, yet Chi might lack detach permission on the source folder or attach permission on the destination folder. The overall operation can still be denied.

This prevents two scenarios: pulling content out of a source management scope the user is not permitted to modify, or placing content into a destination container to exploit its viewer set.

Another product might use project admin permissions instead of folder-level permissions. What matters is stating which permissions authorize changing access scope and checking them before writing parent.

### 8.2. Direct Permissions Are Not Automatically Lost When Changing Parent

Dũng has direct viewer on `d-104`. If the move operation replaces only the parent tuple and preserves direct tuples, Dũng still has a path to view the document.

Similarly, Chi remains direct owner if the workflow does not change owner. An losing permission via the source project does not imply everyone who could previously view the document loses access.

Therefore, the product must choose a move rule:

| Option | Effect on Direct Shares |
|---|---|
| Keep direct shares | Direct grants stay valid if other conditions remain satisfied |
| Remove or restrict shares on move | Requires an explicit, authorized grant-revocation workflow |
| Block move when incompatible shares exist | User must resolve shares before moving |

Do not interpret “moved into a private folder” as “the document is definitely private” if the model still allows direct permission-granting paths.

### 8.3. The Transition Window Must Be Controlled

If the new parent is written before deleting the old parent, the document temporarily has two parents. Under union, viewers from both sides can receive permissions.

If the old parent is deleted before writing the new parent, the document may temporarily have no parent. Users with direct permissions might still view it unless blocked at the application layer.

When the engine supports modifying a set of tuples in a single transaction, use that contract for the relationship data. However, a transaction in the permission store does not automatically cover updating parent in the business database.

A workflow can mark the resource as moving, block affected operations, record intended state, and reopen only when both sides reach consistency. That workflow needs versions or concurrency control so two simultaneous move requests do not overwrite each other.

## 9. Deleting Parents, Orphaned Resources, and Restoration

Deleting a folder containing documents requires a clear business rule. Three common choices in resource design are rejecting deletion while children exist, deleting the entire subtree, or moving children to a specified container.

For authorization, each choice has different impacts:

| Handling | Questions to Resolve |
|---|---|
| Do not delete parent while children exist | Can the child check and delete race with creating a new child? |
| Delete entire subtree | Does the actor have permission across that entire scope? |
| Move children to another container | Does the destination viewer set fit the data? |
| Soft-delete parent | Do inheritance paths through a soft-deleted parent keep evaluating? |

If only the folder record in the business store is deleted while relationship tuples remain, an engine knowing only tuples can still find a permission path to the document. It does not automatically know deletion state in another system.

Conversely, if only the parent tuple is deleted, direct permissions on the document may still remain. “No parent left” is not a full permission revocation mechanism if the permission expression still includes direct owner or viewer.

In this lesson's design, deleted resources or invalid structures are blocked at the serving layer. Cleanup processes can handle relationships afterward, but blocking conditions must be enforced on all relevant read and write paths.

### 9.1. Do Not Attach New Objects to Old Relationships

Suppose folder `f-21` is deleted while related tuples have not yet been cleaned up. If the system creates a new, unrelated folder reusing ID `f-21`, old relationships can accidentally attach to the new object.

An appropriate identifier and lifecycle strategy is needed, such as non-reusable IDs for a resource lifetime or consistently enforced generation distinctions. Changing only a display name does not change the identifier in the permission graph.

Restoring from trash must also be treated as an authorization-impacting state transition. The old parent may no longer exist, the old owner may be deactivated, or the project's viewer set may have changed. Never assume restoring data restores the exact prior access conditions.

## 10. Tenant Is a Boundary That Must Be Protected Separately

Parent–child relationships do not automatically ensure tenant isolation. If a service mistakenly writes an edge from a tenant A document to a tenant B folder, B's permissions can flow onto the document if the model looks only at the parent path.

In the illustrative system:

```text
tenant(document) = tenant(parent_folder)
tenant(folder)   = tenant(parent_project)
```

Tenant values must come from each object's authoritative metadata. Clients must not self-declare them to pass comparisons.

Same-tenant constraints must be checked when creating edges, changing edges, and handling data-ingestion entry points such as background jobs or admin tools. Checking on a primary endpoint does not protect write paths that bypass that endpoint.

Additionally, access paths must verify which tenant the subject is permitted to use. Prefixes such as `tenant-a:d-104` help organize IDs, but are not by themselves an authorization check or an isolation mechanism.

### 10.1. Cross-Tenant Sharing Requires Separate Relationships

If a product allows a document to be shared with an external partner, model invitations, guest standing, or cross-organization grants with explicit scope.

Do not create a fake parent in the partner's tenant merely to get a permission path. The parent edge would then mean both resource containment and sharing, making lifecycle, moves, and deletions hard to control.

Sharing relationships and structural relationships can both participate in decisions, yet should preserve separate meanings so revoking an invitation does not alter the resource tree.

## 11. APIs Must Verify Both the Right Resource and the Right Structure

A nested endpoint might look like:

```text
GET /projects/p-7/folders/f-21/documents/d-104
```

You cannot just check that the user can view `project:p-7` and then load any `documentId`. A caller can keep an authorized project and swap the document ID to one from another project.

For an API whose path represents containment structure, the backend must verify:

```text
document:d-104 actually has parent folder f-21
folder:f-21 actually has parent project p-7
objects belong to a valid tenant
actor has permission to perform the action on document:d-104
```

Checking structure and checking permission are both necessary in this endpoint's contract. Knowing the document is in the right folder does not prove the caller can read it; knowing the caller can view a project does not prove the document belongs to that project.

Pseudocode for the read path:

```text
principal = get_authenticated_identity()

snapshot = load_document_and_verified_parent_path(
    projectId,
    folderId,
    documentId,
    verified_tenant
)

if snapshot does not exist, is inactive, or structure is invalid:
    stop_per_API_contract()

decision = check_permission(
    principal,
    "can_view",
    documentId,
    chosen_model_and_consistency_level
)

if no valid allow decision:
    block_returning_content()

content = read_while_structural_snapshot_still_matches()
return_permitted_content()
```

This is pseudocode, not specific SDK function names. It emphasizes that data determining parent must come from the backend, and returned content must belong to the evaluated resource.

### 11.1. Resource Moves While a Request Is Running

Suppose at check time, `d-104` is still in folder `f-21`. Before content is returned, the document is moved to folder `f-90`, where the actor lacks permission.

If the PEP still uses a decision based on the old structure to read the new state, it uses a result outside the original assumptions. Structural versions, conditional reads, snapshots, or suitable coordination mechanisms can detect changes.

Checking only a content version may not suffice if parent changes without bumping content version. Identify which version covers permission-affecting changes.

A relationship store's consistency token, if supported by the engine, also does not prove the business data snapshot is at the same state. The system must coordinate those two sources rather than treating a timestamp as a shared transaction.

### 11.2. Listing and Searching Are Separate Access Paths

In this lesson's model, folder viewers derive permission to view child documents. Even so, listing APIs still need a contract covering scope, active resources, pagination, and exposed metadata fields.

For Dũng with direct viewer only on `d-104`, permission to open that document does not automatically grant permission to list the folder. If the product has a “shared with me” screen, that screen can query documents Dũng is allowed to view via a different path.

Do not return counts, filenames, search snippets, or breadcrumbs of restricted resources before permission filtering. Checking permission at the file-open endpoint is insufficient if search results already contain sensitive details.

## 12. Consistency and Caching When Permissions Flow Through Ancestors

A grant on a project can affect many documents through folders. When revoking a project viewer, the affected decision scope can be the entire subtree of child resources.

If a cache knows only `user + document + action` and has no way to reflect ancestor relationship changes, stale results can continue granting access after the project grant was revoked.

Change sources to consider include:

```text
Direct grants on the document
Grants on ancestor folders or project
Document's parent
Folder's parent
Active authorization model
Application-layer tenant, account, and resource states
```

A system can use graph revisions, change-driven invalidation, staleness bounds, or a combination. It is not always necessary to materialize viewer lists for every child, but you must know which facts a decision depends on.

OpenFGA distinguishes latency-preferring modes from modes that bypass query caches to read more directly. Its documentation also notes that a Check immediately after writing a tuple may not reflect the change if cached results are used. [OpenFGA, Query Consistency Modes](https://openfga.dev/docs/interacting/consistency)

Choosing an engine consistency level solves part of reading relationships. It does not replace update protocols across the business database, relationship store, PEP caches, and search indexes.

### 12.1. Revoking One Path Does Not Guarantee Losing All Access

If An has viewer on the project and also direct viewer on the document, removing project viewer removes only one path. The remaining direct path can still allow viewing the document.

When investigating “why is access still allowed after revocation?”, distinguish:

- Data or caches do not yet reflect the revocation.
- Data updated, but another permission-granting path remains.
- The endpoint checked the wrong action or wrong object.
- An execution path skipped permission checks.

A useful explanation states the permission path making the result true—for instance, “direct viewer of document”—rather than returning only a Boolean.

### 12.2. Precomputed Permission Replicas Must Follow Tree Lifecycle

Copying project viewers down onto each document can reduce query cost, but creates synchronization obligations. When adding a viewer, removing a viewer, or moving a subtree, all affected replicas must be updated accurately.

If a product uses precomputed data for search, define whether it is the final decision source or merely a candidate filter. A candidate filter allows re-checking permissions before returning results, while still needing to avoid leaking restricted data in intermediate steps.

A stale index must not be treated as accurate simply because the permission-checking engine is up to date. Each replica has its own freshness and recovery behavior.

## 13. Expanding to Nested Folders

The lesson's main model allows folders to have only a project parent. If adding subfolders inside folders, both the schema and structural invariants must be updated explicitly.

Desired example:

```text
project:p-7
└── folder:f-21
    └── folder:f-22
        └── document:d-104
```

View permission can be defined recursively to traverse multiple folder levels. When doing so, depth and branching affect query cost. A graph with many overlapping paths can demand more work than a shallow tree.

Do not interpret ReBAC as “find any path connecting user to resource”. The engine follows only relations and permission expressions permitted by the model. An unreferenced `related_to` edge will not grant permissions merely because it connects two objects.

### 13.1. Preventing Cycles on the Write Path

Prevent cases like:

```text
folder:f-21 --parent--> folder:f-21

folder:f-21 --parent--> folder:f-22
folder:f-22 --parent--> folder:f-21
```

Before moving a folder into another folder, verify the destination does not lie inside its own subtree. If multiple parent-changing operations run concurrently, checking beforehand and writing separately can still create cycles; use appropriate concurrency control.

Do not rely on engine depth limits or timeouts as a substitute for structural invariants. When evaluation cannot complete, the system must treat it as an error or indeterminate result per contract, never convert it into an allow.

In the initial three-tier model, type restrictions prevented certain folder cycles. Once parent types are broadened, that assumption must be revisited.

## 14. Scenarios for Testing the Design

This table contains educational cases for evaluating a parent–child design; it does not claim application tests were run:

| Scenario | Expectation Under Lesson Design |
|---|---|
| An is viewer of document's ancestor project | Allowed to view document via inheritance path |
| An tries to edit document using only project viewer | Denied |
| Dũng is only direct viewer of one document | Can view that document; does not auto-view folder or siblings |
| Client claims an allowed folder while document is in another folder | Nested endpoint rejects spoofed structure |
| Document editor tries to change parent | Denied if lacking required move permissions |
| Actor can move document but cannot attach to destination | Entire move operation denied |
| Move document to another project in same tenant | Inherited permissions recalculate via new parent once effective |
| Document still has direct viewer after move | Direct viewer remains a permission path if policy keeps grants |
| Write parent from tenant A document to tenant B folder | Blocked on write path and never used to grant permissions |
| Revoke project viewer while user retains document viewer | User still has direct permission path |
| Soft-delete folder before tuple cleanup | Serving layer blocks by status; old tuple insufficient to serve data |
| Two competing move requests | No unintended two parents or silent overwrite |
| Restore resource whose old parent is invalid | Passes through structure and permission verification before serving |
| Evaluation exceeds limit or times out | Error never used as grounds to allow |
| Add second parent violating application invariant | Change rejected rather than expanding permissions via union |

A test case should observe both authorization outcomes and real side effects: is content returned, was parent changed, were direct permissions kept or removed per choice, and was an intermediate state served?

Do not test only allowed cases. Cross-tenant, sibling-branch, direct-permission, and inherited-permission scenarios are where it is easiest to catch a model granting broader access than intended.

## 15. Questions That Help Read a Parent–Child Model

When encountering a parent relationship in an IAM design, determine whether it represents resource containment, a management boundary, or merely a navigation link. Then read each permission to see exactly which permission on the parent it references.

Next, trace structure-modifying operations. Who can create children, who can attach or detach edges, who can move subtrees, and what happens to direct grants upon moving? Those answers govern permission lifecycles, not just tree layout on screen.

Finally, inspect the boundary between the model and enforcement system: where does tenant come from, which structural data is authoritative, where is deletion state checked, and when two stores are inconsistent how are requests handled? A parent–child relationship becomes a trustworthy authorization mechanism only when both permission derivation and relationship modification paths are controlled.
