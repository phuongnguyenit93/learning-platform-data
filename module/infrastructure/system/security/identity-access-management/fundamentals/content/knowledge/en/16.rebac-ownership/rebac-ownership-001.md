# Relationship-Based Access Control

## 1. What Problem Does ReBAC Solve?

In a collaborative application, authorization questions are often tied to a specific resource: “Can Lan edit this planning document?”, “Can members of the design group view documents of project Phoenix?”, or “Who can change the document owner?”. A coarse-grained role such as `EMPLOYEE` is not enough to answer these questions.

Relationship-Based Access Control, abbreviated **ReBAC**, is a way of modeling authorization based on relationships among subjects, resources, and related objects. A person's permissions can come directly from a relationship with a document, or indirectly through groups, projects, and derivation paths allowed by policy. OpenFGA describes the check problem in terms of whether a user has a qualifying relationship with an object; the model determines which relationships represent permission to perform an action. [Source: OpenFGA — Get Started with Modeling](https://openfga.dev/docs/modeling/getting-started).

For example, the business rules of a document management system might specify:

- Document owners can view, edit, share, and delete the document.
- Users assigned the editor relation can view and edit the document.
- Project members can view documents belonging to the project.
- Users granted only viewer access can view that document.

A person may be an editor on document A, a viewer on document B, and have no access at all on document C. ReBAC expresses these scopes via relationships on each object instead of requiring a system-wide role for every person-and-resource combination.

In IAM, ReBAC belongs to **authorization**. It uses an authenticated identity to make access decisions. It does not replace sign-in, MFA, session management, or account provisioning and deprovisioning workflows.

## 2. Components of a ReBAC Model

### 2.1. Subject, Resource, Relation, and Action

| Component | Meaning | Example |
| --- | --- | --- |
| Subject or principal | Identity requesting to perform an action | `user:lan`, a workload identity |
| Object or resource | Protected target object | `document:acme/plan` |
| Relation | Relationship declared in the model | `owner`, `editor`, `member`, `project` |
| Action or permission | Business action that needs authorization | `can_view`, `can_edit`, `can_share` |
| Authorization model | Object types and permission derivation rules | Editor has edit and view permissions |
| Relationship data | Specific relationships that currently exist | Lan is an editor of the planning document |

Not every relationship connects a person directly to a resource. The `project` relation may connect a document to a project; the `member` relation connects a person to a group. The model combines them to derive the final access permissions.

A business graph may contain many edge types such as “commented on”, “viewed”, or “tagged”. They affect authorization only if the policy specifies so. The mere fact that two objects are linked in a database does not automatically grant access.

### 2.2. Relationship Tuple

A relationship is typically represented by a tuple with three components. This lesson uses the notation:

```text
object#relation@subject
```

Examples:

```text
document:acme/plan#owner@user:thao
document:acme/plan#editor@user:lan
group:acme/design#member@user:minh
```

The first line means Thao has the owner relation with the planning document. The third line means Minh belongs to the design group.

This is a presentation notation, not a universal API format across all products. With an API taking three separate fields, the same editor relationship can be represented as follows:

```json
{
  "user": "user:lan",
  "relation": "editor",
  "object": "document:acme/plan"
}
```

The order of JSON fields does not matter; the meaning of each field must match the system in use. Some products call the subject field `subject`, while others use `user`.

### 2.3. Object Type Is Part of the Meaning

`user:42`, `group:42`, and `document:42` are distinct objects. Using just the number `42` without a type or namespace easily causes confusion across data domains.

The model also needs to restrict the types of subjects assignable to each relation. For example:

- `document.owner` accepts a user.
- `document.project` accepts a project.
- `group.member` accepts a user in this simple example.

Type restrictions help catch invalid tuples, but they do not yet guarantee all business invariants. Rules like “each document has only one owner” or “a document belongs to only one project” may still require additional constraints in the data-write workflow.

## 3. Distinguishing Stored Relationships from Derived Permissions

Suppose the following tuple exists:

```text
document:acme/plan#editor@user:lan
```

This tuple describes a fact in the authorization data: Lan is an editor of the document. To know whether Lan can view it, we must consult the model:

```text
can_view = viewer OR editor OR owner
can_edit = editor OR owner
can_share = owner
```

Under that model, Lan can view and edit, but cannot share. The name `editor` does not automatically carry a fixed meaning across all applications; policy is what decides what an editor can do.

Decisions can be viewed in the form:

```text
decision = evaluate(model, relationship_data, subject, permission, object)
```

This conceptual formula emphasizes that **the model and relationship data must go together**. The same set of tuples under a different model can produce different permissions. With the same model, changes in group membership can also change the decision.

In systems that use relations to represent permissions as well, `can_view` may be a computed relation. Naming differences across products do not erase an important distinction: what is directly granted data versus what is a derived result.

Separating these two layers also helps prevent unintended permission-granting paths. If `can_share` is derived solely from owner, the tuple-writing API should not allow callers to arbitrarily insert a direct `can_share` tuple to bypass the owner management workflow.

## 4. Userset: Granting Permissions to a Set of Users via a Relationship

If all members of the design group need to join a project, duplicating each person into a separate grant creates extra data that must be maintained. ReBAC can reference the set of people holding a relationship with a group object.

In OpenFGA notation:

```text
group:acme/design#member
```

is the userset consisting of people who have the member relation with that group. A userset is represented by `object#relation`; it allows a relation on a resource to reference a set of users. [Source: OpenFGA — Usersets](https://openfga.dev/docs/modeling/building-blocks/usersets).

Example:

```text
group:acme/design#member@user:minh
project:acme/phoenix#member@group:acme/design#member
```

Minh is a member of the design group, and the design group's member set is assigned as a member of project Phoenix. Under a policy that allows this derivation path, Minh is a project member.

Here, `group:acme/design` and `group:acme/design#member` are not synonymous. The first value refers to the group object; the second refers to the set of members of the group. Writing the wrong one can cause the tuple to be rejected or carry a different meaning than intended.

When Minh leaves the group, the application does not necessarily have to find and delete an individual project-member grant for Minh if that permission only came through the userset. However, if Minh still holds a direct grant or another path, permissions through that path can still exist.

## 5. End-to-End Example: Groups, Projects, and Documents

### 5.1. Business Policy of the Example

Suppose the system has three business object types—group, project, and document—along with the user type. We choose the following rules:

1. Members of a group can become project members through that group.
2. Project members can view documents linked to the project.
3. Document editors can view and edit the document.
4. Document owners can view, edit, share, and delete the document.
5. Project members do not automatically have permission to edit, share, or delete documents.

The fifth rule is an intentional business decision. Another project might want a different policy; the model should be modified and its impact tested rather than inferring behavior from relation names.

### 5.2. Relationship Data

Assume the following hypothetical data:

```text
group:acme/design#member@user:lan
group:acme/design#member@user:minh

project:acme/phoenix#member@group:acme/design#member

document:acme/plan#project@project:acme/phoenix
document:acme/plan#owner@user:thao
document:acme/plan#editor@user:lan
document:acme/plan#viewer@user:bao
```

The `acme/` prefixes help human readers see the organization scope in the IDs. They do not enforce tenant isolation on their own; tenant checks still must be designed and implemented.

### 5.3. Graph View

```mermaid
flowchart LR
    Lan["user:lan"] -->|member| Design["group:acme/design"]
    Minh["user:minh"] -->|member| Design
    Design -->|"member via userset"| Phoenix["project:acme/phoenix"]
    Phoenix -->|"document's project"| Plan["document:acme/plan"]
    Lan -->|editor| Plan
    Thao["user:thao"] -->|owner| Plan
    Bao["user:bao"] -->|viewer| Plan
```

The arrows in the diagram are drawn in the direction of interpretation from person to resource for readability. The tuple `document#project@project` still stores the project relation on the document object as presented above.

The diagram helps reveal connection paths, but any arbitrary path is not enough to answer allow. For an edit request, the policy must allow that exact kind of derivation path.

### 5.4. Illustrative Model in OpenFGA DSL

The following example uses OpenFGA's modeling language to express the chosen policy. This is an educational example; the lesson does not deploy a server or SDK.

```text
model
  schema 1.1

type user

type group
  relations
    define member: [user]

type project
  relations
    define member: [user, group#member]

type document
  relations
    define project: [project]
    define owner: [user]
    define editor: [user, group#member]
    define viewer: [user, group#member]

    define can_view: viewer or editor or owner or member from project
    define can_edit: editor or owner
    define can_share: owner
    define can_delete: owner
```

Meaning of the key elements:

- `[user, group#member]` allows assigning a person directly or referencing the member set of a group.
- `member from project` retrieves the project objects associated with the document and then evaluates the member relation on those projects.
- `can_view` has multiple allow paths, combined with `or`.
- `can_share` is derived from owner, with no declaration allowing direct assignment.

Parent-child object relationships create permission inheritance only when the model has corresponding rules. OpenFGA's documentation on parent-child objects also distinguishes object links from policies that allow a relation on a parent object to affect a child object. [Source: OpenFGA — Parent-Child Objects](https://openfga.dev/docs/modeling/parent-child).

### 5.5. Deriving a Specific Decision

Request:

```text
subject    = user:minh
permission = can_view
object     = document:acme/plan
```

Explanation trace against the data above:

1. Minh has no direct viewer, editor, or owner grant on the document.
2. The document has a project relation to project Phoenix.
3. The project accepts the design group's member set as member.
4. Minh belongs to the design group.
5. The `member from project` branch is satisfied, so Minh can view.

For `can_edit`, the model checks only the document's editor or owner. Minh holds neither relation and therefore cannot edit, even though Minh is still a project member.

### 5.6. Expected Results

| User | View | Edit | Share | Delete | Basis |
| --- | --- | --- | --- | --- | --- |
| Thao | Yes | Yes | Yes | Yes | Direct owner |
| Lan | Yes | Yes | No | No | Direct editor; also belongs to project |
| Minh | Yes | No | No | No | Project member via group |
| Bao | Yes | No | No | No | Direct viewer |
| Vy, no relevant relations | No | No | No | No | No qualifying allow branch |

The table describes permissions specifically for `document:acme/plan`. This result cannot be used to conclude that Lan can edit every document in Acme.

## 6. Union, Intersection, and Exclusion Conditions

### 6.1. Union: At Least One Qualifying Path

In the example:

```text
can_edit = editor OR owner
```

The user only needs to belong to one of the two sets. If a person is both editor and owner, edit permission is still a single allow outcome; there is no addition or multiplication of “permission counts”.

An important consequence for revocation: deleting one permission-granting path does not necessarily flip the decision to deny.

### 6.2. Intersection: Must Satisfy Multiple Sets

Another rule might require:

```text
can_download = can_view AND active_employee
```

This is a conceptual expression for set intersection. The exact syntax depends on the system and where the `active_employee` relation is stored.

A person with whom a document was shared but who is no longer an active employee will not satisfy this download rule. Conversely, merely being an active employee is not sufficient if that person does not have view permission.

It must be clearly defined whether the rule applies to external guests. An overly broad intersection condition can accidentally block all legitimate guest users.

### 6.3. Exclusion and Deny

Some engines support set difference or blocklists, for example conceptually:

```text
can_view = potential_viewers EXCEPT blocked_users
```

One should not assume every ReBAC engine shares the same syntax, precedence order, or deny semantics. If exclusion is used, determine whether it applies to the entire allowed set or only one branch of the expression.

For example, excluding blocked users from the viewer branch while still allowing access via the editor branch can differ completely from a business requirement stating “blocked users cannot view via any path”.

In the model in section 5, we use only allow branches. Without a matching allow rule, the check result is not granted; there is not yet a separate blocklist in that model.

## 7. How Does ReBAC Relate to RBAC, ABAC, and ACL?

| Approach | Typical Focus for Expressing Policy | Example |
| --- | --- | --- |
| RBAC | Roles and permissions attached to roles within a defined scope | Repository maintainer can merge |
| ABAC | Attributes of subject, resource, and context | Employee in the right department, compliant device |
| ReBAC | Relationships and derivation rules across related objects | Project member can view documents belonging to the project |
| ACL | Permission entries attached to a resource | This document grants read to Lan, write to Minh |

These approaches can be combined. A simple ACL can be represented by direct relationships; a project-scoped role can be a `project.maintainer` relation; a time condition can be added to a relationship-based decision.

The useful distinction lies in how the problem is modeled, not in what label a product uses. A system called RBAC may still support resource-scoped roles and inheritance. A system called ReBAC must still have an explicit policy to turn relationships into permissions.

Combined example:

```text
Can export report if:
  has relationship allowing reading the report
  AND account is active
  AND session meets step-up authentication requirements
```

The relationship explains why the user is connected to the report. Account and session conditions enforce additional requirements. Having completed MFA does not by itself prove the user has permission on a specific resource.

## 8. Ownership Is a Relationship Requiring Its Own Policy

In the example, owner has the most permissions on the document. That comes from the definitions of `can_view`, `can_edit`, `can_share`, and `can_delete`.

Owner is not necessarily synonymous with:

- Record creator.
- Billing payer.
- Business accountable person.
- System-wide administrator.
- Owner of every underlying resource.

An employee may create a document on behalf of a project while the document belongs to the organization. A deactivated account may also still appear in the document creation history. Therefore, the `created_by` field and the owner relationship must be distinguished if their business semantics differ.

The ownership transfer process must answer who can initiate it, whether the recipient is valid, whether acceptance is required, and at what point old permissions are revoked. If the requirement is a single owner, that invariant must be preserved under two concurrent transfer requests.

The DSL example in section 5 only restricts owner to the user type. It does not automatically guarantee exactly one owner, implement a transfer workflow, or specify how to handle a locked owner account.

## 9. Integrating with Application Processing Flows

### 9.1. Identity Must Come from an Authenticated Source

The backend must not take a `userId` sent by the browser and treat it as a proven identity. The principal must come from a trustworthy authentication mechanism, such as a backend-verified session or a thoroughly validated token.

Similarly, the client must not self-submit a tuple saying “I am the owner” as trusted evidence for the current request. Every relationship affecting permissions must have a controlled source and write workflow.

### 9.2. Check the Right Permission on the Right Resource

The following pseudocode illustrates the processing order for a document read request:

```text
principal = authentication.requirePrincipal()

document = repository.findMetadata(documentId)
requireDocumentExists(document)

tenantPolicy.requireAccessToTenant(principal, document.tenantId)

decision = authorization.check(
    subject = principal.canonicalSubject,
    permission = "can_view",
    object = document.canonicalObject
)

if decision is not ALLOW:
    stopRequestWithoutReturningDocumentContent()

return repository.readContent(document.id)
```

This is product-agnostic pseudocode. Internal metadata is used to identify the resource and tenant; the application does not return document content to the caller before the authorization decision.

For update requests, check `can_edit` instead of reusing `can_view`. For sharing changes, check share management permission. Read permission does not implicitly entail any other operation.

### 9.3. Enforce at the Business Execution Point

Hiding the “Delete” button in the UI makes the experience clearer, but the delete API must still check permissions. Other invocation paths such as background jobs, internal APIs, data exports, and file downloads also need to enforce corresponding policies.

If a background job acts on behalf of a user, clearly define whether it uses the user's permissions, workload permissions, or a bounded delegation mechanism. A broadly privileged service account should not by default be allowed to carry out every request a client submits.

### 9.4. Distinguish Deny from Indeterminate Decisions

The engine may return deny, network errors, timeouts, or model errors. For the protected resource in this example, only an explicit allow result permits returning data.

Operationally, business denies and infrastructure errors should be logged differently for investigation. The application may return an appropriate service error when the engine is unavailable, rather than labeling the user “unauthorized” in every case.

Whether to return 403 or conceal resource existence with another response depends on the API policy. Regardless of the choice, do not return sensitive content or metadata before completing access control.

## 10. Who Is Allowed to Modify the Relationship Graph?

A permission-reading model can be correct while the system is still bypassed if the relationship-writing API is unprotected.

Suppose Lan is an editor. Under the policy in section 5, Lan can edit content but cannot share. If the backend allows Lan to call an arbitrary tuple-writing API, Lan can add:

```text
document:acme/plan#owner@user:lan
```

The engine will then evaluate accurately according to the new data and grant Lan owner permissions. The flaw lies in the workflow that allowed modifying authorization data.

A tuple-write request must enforce at least the following business checks:

- Does the caller have permission to make this type of relationship change?
- Do the object and subject exist, remain active, and fall within an allowed scope?
- Does the relationship match the model's types and constraints?
- Does the change violate invariants such as a single owner or a single project?
- Which indirect permissions will be granted or revoked?

Even structural-looking relationships can alter permissions. Moving a document to another project can grant view access to all members of the new project. Editing group membership can affect many resources referencing that group.

Therefore, APIs for “move document”, “add group member”, and “transfer ownership” must all be treated as authorization-impacting operations.

## 11. Revoking Permissions: All Granting Paths Must Be Considered

Returning to Lan in the example, Lan can view the document through two paths:

```text
Path A: Lan → document editor → can_view
Path B: Lan → group member → project member → can_view
```

If only the editor tuple is deleted:

```text
document:acme/plan#editor@user:lan
```

then Lan loses edit permission but can still view via project membership.

If Lan is only removed from the group, Lan can still view and edit thanks to direct editor. Removing all permissions on the document requires evaluating all remaining granting paths and the policy of each path.

This also applies when a user leaves the company. The offboarding workflow may need to lock the identity, terminate sessions, revoke tokens, and handle related relationships. Simply removing one membership does not guarantee all direct grants have disappeared.

Fine-grained permissions should not be stored in a long-lived token and treated as valid until token expiration. Changes in the relationship graph can make the permission snapshot inside the token stale. If such a mechanism is used, define how long stale permissions may remain valid and how revocation requirements are satisfied.

## 12. Consistency and the Window Between Check and Use

### 12.1. Caches Can Hold Stale Decisions

Suppose the system has just revoked Bao's access, but a cache still holds a previous allow result. While the cache is not yet updated, Bao may still be accepted if the checking flow continues using the old result.

A decision cache key typically needs to distinguish at least principal, permission, object, and model/tenant scope. Context conditions affecting the decision must also be considered; using only `documentId` as a key is insufficient.

In OpenFGA, current documentation describes that the `MINIMIZE_LATENCY` mode may use caching, while `HIGHER_CONSISTENCY` bypasses the cache to query the database. This is a guarantee of a specific query option and should not be interpreted as a global transactional guarantee across all related systems. [Source: OpenFGA — Query Consistency Modes](https://openfga.dev/docs/interacting/consistency).

When designing revocation, define the maximum acceptable delay, how caches are invalidated, and which actions must require fresher data. Increasing TTL to improve performance always needs to be evaluated alongside revocation requirements.

### 12.2. Business Data and Relationships Can Diverge

Creating a document typically requires writing the business record and establishing the owner. If the two operations belong to two different data stores, one may succeed while the other fails.

The system may choose to keep the document in a not-ready state until relationship creation completes, or use a synchronization mechanism with retries and reconciliation. When using an outbox, remember it supports reliable event delivery but does not turn two systems into one synchronous transaction.

Merely logging “permission grant event sent” does not prove the engine received and applied the relationship. For permission revocation, define which milestone counts as complete and how the synchronization window is handled.

### 12.3. TOCTOU

Time-of-check to time-of-use occurs when state changes between checking permission and performing the action.

Example:

```text
t1: check sees Thao is allowed to transfer owner
t2: another request transfers owner away from Thao
t3: original request proceeds to write the change based on the t1 decision
```

Depending on criticality, the application may need resource version checks, re-checking near the write point, locking, or an appropriate transactional mechanism. An earlier call to the engine does not by itself protect invariants against concurrent modifications.

Zanzibar is a landmark work on relationship-based authorization systems in which consistency between ACL changes and object content is an explicit design goal. These guarantees come from the system's architecture, not merely from adopting the ReBAC model name. [Source: Pang et al. — Zanzibar, USENIX ATC 2019](https://www.usenix.org/conference/atc19/presentation/pang).

## 13. Tenant Isolation and Inheritance Limits

### 13.1. Namespaces Do Not Replace Tenant Controls

IDs like `document:acme/plan` help prevent collisions and make lookups convenient. However, if an API still allows writing:

```text
project:acme/phoenix#member@group:other-company/design#member
```

then a group belonging to another organization can receive permissions under the model. The string `acme/` does not block this tuple on its own.

Tenant checks must be performed in the relationship-creation workflow, resource scope must be validated in requests, and access to the authorization store must be restricted. If business rules allow cross-organization collaboration, that exception must be modeled explicitly instead of inadvertently allowing arbitrary cross-tenant relationships.

Identities must also be mapped to canonical IDs. If two identity providers have the same local subject value, the application must not merge them solely because of that matching string. Mapping must account for the identity issuer.

### 13.2. Structural Relationships Do Not Decide Inheritance Automatically

In the section 5 model, every project member can view documents linked to the project. If the business wants a private document inside the project that does not inherit view access, the current model does not yet support it.

It may be necessary to separate relationships used for data organization from relationships used for permission inheritance, or add an appropriate representation for private documents. Simply adding a `private=true` column to the database will not change engine results if that column does not participate in the decision.

When a folder tree exists, determine:

- Which permissions are inherited down to children?
- Can inheritance be broken?
- When does moving a folder change permissions?
- Can sharing permissions on a child be broader than on the parent?

For business cases requiring a tree structure, the write workflow must also prevent cycles. The engine's loop-protection mechanism does not replace business invariants for the folder tree.

## 14. List Queries, Explanations, and Auditing

### 14.1. Checking One Object vs. Finding Viewable Objects

Checking:

```text
Can Minh view document X?
```

differs from:

```text
Which documents can Minh view?
```

The second requirement affects search, pagination, and list filters. A system may query accessible resources, filter data queries by the result set, or perform batched checks with an appropriate strategy.

One should not return a list of document titles, total result counts, or sensitive snippets to the client and only hide unauthorized items in the UI. Such secondary data can also leak information.

If filtering permissions after fetching each page, handle sparse pages, missing results, and permission-inaccurate totals. When returning detailed content, still ensure appropriate permissions at execution time because earlier list results may already be stale.

### 14.2. Explaining a Result

A useful explanation for an administrator might be:

```text
Minh can view the planning document
because Minh belongs to the design group,
the design group is a member of project Phoenix,
and the planning document inherits view permission from project members.
```

Not every engine returns full explanation paths. If a product supports this feature, restrict who can view it because group memberships and resource structures can be sensitive data.

Furthermore, one explanation path does not prove it is the only granting path. This is especially important when using explanation results to handle revocation requests.

### 14.3. Auditing Changes and Decisions

Relationship change logs should identify who made the change, what changed, on which resource, in which tenant, and through which workflow. Decision logs can record principal, action, resource, outcome, correlation ID, and model version if available.

Do not put tokens, session secrets, or full sensitive data into logs. Granularity and retention periods should match investigative needs and the system's data protection rules.

Adding one person to a large group can grant permissions to many resources without any direct tuple on individual documents changing. Therefore, auditing only direct grants on documents will miss part of actual permission changes.

## 15. Performance and Model Lifecycle

Tuple count is only one factor. Inheritance depth, number of branches to evaluate, nested groups, and query type also affect evaluation cost.

A model with many `or` branches may need to explore multiple paths before concluding deny. A query listing all resources can be more expensive than checking a single specific resource. Therefore, measure against real business workloads, including denied cases.

Generally useful design practices include setting meaningful limits on business structures, avoiding unnecessary relationships, using batched queries where appropriate, and tracking latency percentiles. Do not automatically relax permissions when queries hit limits or time out just to “keep the system running”.

Changing the model is also changing authorization behavior. For example:

```text
Before: can_edit = editor OR owner
After:  can_edit = editor OR owner OR member from project
```

After this change, Minh can edit documents even though tuple data has not changed. A model deployment process must evaluate which permissions are broadened or narrowed, use deterministic versioning, and have an appropriate rollback strategy.

Rolling back a model does not necessarily undo all consequences of relationship changes written while the new version was active. Compatibility between model versions and existing data must be evaluated.

## 16. Self-Check with Business Scenarios

The scenarios below help learners reason on the section 5 model. They are not reports of having tested a live system.

| Scenario | Expected Outcome | Point to Explain |
| --- | --- | --- |
| Minh views the planning document | Allow | Path via group and project |
| Minh edits the planning document | Deny | Project member is not in can_edit |
| Lan edits the document after leaving the design group | Still allow | Direct editor still exists |
| Delete Lan's editor while Lan stays in the group | Lan can still view, cannot edit | View permission still has path via project |
| Bao shares the document with someone else | Deny | Viewer does not have can_share |
| Vy guesses the exact document ID | Deny | Knowing an ID does not create a relationship |
| Change the document's project | Must recompute who can view | Project member set changes |
| Engine times out on a read request | Do not return the document from this check flow | No allow decision obtained |
| API attempts to add another tenant's group to the project | Blocked if business rules forbid cross-tenant collaboration | Tenant constraint in write workflow |
| Two concurrent requests to transfer owner | Must preserve ownership invariant | Data-type model alone does not solve concurrency |

A follow-up exercise is to add the requirement “someone who can view is not necessarily allowed to download”. Determine whether a separate permission is needed, which relations are included in that permission, and which data-returning channels must check it.

When reading or designing a ReBAC model, always identify three parts: the relationship data that exists, the permission-derivation rules applied, and the backend point enforcing the decision. Those three parts help explain why a request is accepted as well as pinpoint where to change things when access does not match business requirements.
