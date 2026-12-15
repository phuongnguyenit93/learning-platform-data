# Shared Resource

## 1. Shared Resources in Identity and Access Management

A **shared resource** is a resource used by multiple subjects according to defined permissions. It may be a document, folder, dashboard, repository, report, or dataset. Multiple subjects access the same object yet may be permitted to perform different actions.

For example, architecture document D-108 can be shared as follows:

- Lan manages the document and its sharing permissions.
- Members of the Platform team can edit content.
- Bảo can view to leave feedback during a review round.
- Members of the Audit group can view via the folder containing the document.

In IAM, the problem is not merely flipping a `shared=true` flag. The system must answer: shared with whom, on which resource, what can they do, from when to when, can they re-share, and how is it revoked?

A shared resource also does not mean everyone shares one account. Each person still needs a separate identity so the system can authenticate, check permissions, and trace actions. Sharing the owner's password with the whole team destroys the ability to distinguish who performed an operation and makes revoking one person's access hard to control.

## 2. Sharing Access Differs from Copying and Transferring Ownership

### 2.1. Sharing the Same Resource

When sharing D-108, granted users access the same resource with a stable ID. Content changes are performed on that object under the application's collaboration mechanics.

```text
Lan ── owner ────┐
                 │
Platform team ───┼── document:acme/D-108
                 │
Bảo ── viewer ───┘
```

Each person having a different display URL does not necessarily create different resources. Conversely, having the same UI path does not prove everyone holds the same permissions.

### 2.2. Copying Creates a New Object

If Bảo creates a copy D-209, the copy is a different resource. D-108's permissions do not automatically determine D-209's permissions unless the product has an explicit policy.

Revoking read access on D-108 does not automatically recall data Bảo already downloaded or a copy legitimately created beforehand. Application access control primarily governs subsequent accesses through channels it manages.

Therefore, “can view”, “can download”, “can export”, and “can make a copy” may require different permissions. Disabling a download button in the UI is also not an absolute guarantee that a viewer cannot save the information.

### 2.3. Ownership Transfer Is an Administrative Permission Change

Sharing editor permission with Minh does not mean transferring owner from Lan to Minh. An owner may have permissions to manage access, transfer ownership, or delete the resource that an editor lacks.

Who truly owns the resource also depends on business rules: an individual, a group, or an organization. The document creator, most recent editor, and business accountable person are not necessarily the owner under the authorization model.

Ownership transfer workflows must be designed separately if they affect administrative responsibilities and the ability to revoke the former owner's access.

## 3. What Must a Sharing Grant Describe?

A **sharing grant** is a permission grant under the application's policy. A subject–relation–resource triple can represent the core relationship, yet sharing workflows typically need additional administrative data.

| Component | Question to Answer | Example |
| --- | --- | --- |
| Resource | Which object is being shared? | `document:acme/D-108` |
| Grantee | Who or which subject set receives it? | `user:u-bao`, Platform team members |
| Role or relation | Which relationship is assigned? | viewer, editor |
| Effective permission | What does that relation allow doing? | Read or edit content |
| Grantor | Who initiated the share? | `user:u-lan` |
| Scope | Only one object or including children? | Only D-108 |
| Conditions | When is the grant usable? | Unexpired, active account |
| Source | Does permission arrive directly or indirectly? | Direct share, group, parent folder |
| Lifecycle | Who modifies, extends, or revokes? | Owner manages grants |
| Re-sharing | Can recipients grant access to others? | No for viewer and editor in example |

Not all of this information must live in the same tuple. An engine may store relationships and conditions, while a business service holds grant IDs, approvers, and change history.

The point to keep clear is never equating one grant row with the recipient's full effective permissions. One person can receive the same action via multiple grants or through inheritance relationships.

## 4. Ways of Sharing a Resource

### 4.1. Direct Sharing to an Identity

Owner grants viewer to Bảo on D-108. This is easy to explain because the grant binds to one exact person and one resource.

A drawback is that grant counts can grow when sharing with many people. When users change roles or leave the organization, direct grants also need review in the permission lifecycle.

Recipient identity must map to a stable ID. Do not treat a display name or unverified email as enough to assign permissions to an existing account.

### 4.2. Sharing with Members of a Group

D-108 is granted editor to the Platform group's member set. When Minh is added to the group, Minh can receive permissions through the group without creating a direct grant on every document.

A userset representation might be:

```text
group:acme/platform#member
```

OpenFGA uses relationships on groups to model granting permissions to a group's member set on a resource. This is a useful model for team-based sharing. [Source: OpenFGA — User Groups](https://openfga.dev/docs/modeling/user-groups).

Group administration thereby becomes part of access administration. Adding someone to a group can simultaneously open permissions across many resources shared with that group.

### 4.3. Inheritance Through a Containing Resource

A document inside a folder can be permitted to inherit view permissions from the folder. This reduces the number of grants created per document, while widening the blast radius of folder permissions.

The “inside folder” relationship leads to inheritance only when policy specifies so. A system can also distinguish folders used for data organization from containers used for permission inheritance.

When inheritance exists, the UI should show where permissions come from. A manager may not be able to delete a permission directly on a child document if the permission actually originates at the parent folder.

### 4.4. Sharing Within or Outside the Organization

“Acme employees” is a different subject set from “all logged-in users”. Intra-organization sharing must rely on membership or a trustworthy organization-identification mechanism.

Sharing with external guests usually requires a guest identity, an invitation workflow, or a controlled link mechanism. A guest relationship with a document does not necessarily make the guest a member of the entire tenant.

### 4.5. Public Sharing and Link Sharing

Public sharing permits a very broad set to access under policy. Link sharing can be simply sending a resource address, or issuing a link carrying an access capability. These two approaches have different trust boundaries and will be analyzed later.

## 5. ReBAC Example: One Document Shared via Multiple Paths

### 5.1. Example Context

Document D-108 belongs to Acme and resides in the Architecture folder. We choose the following data:

```text
document:acme/D-108#owner@user:u-lan
document:acme/D-108#viewer@user:u-bao
document:acme/D-108#editor@group:acme/platform#member
document:acme/D-108#parent@folder:acme/architecture

group:acme/platform#member@user:u-minh
group:acme/platform#member@user:u-linh

folder:acme/architecture#viewer@group:acme/audit#member
group:acme/audit#member@user:u-ha
group:acme/audit#member@user:u-bao
```

This lesson uses `object#relation@subject` notation to present tuples. This is not a universal API format across all products.

Bảo has direct viewer and is also a member of the Audit group. Hà has only the path through the Audit group. Minh and Linh have editor paths through the Platform group.

### 5.2. Chosen Policy

We define:

```text
can_read(document)
    = viewer(document)
      OR editor(document)
      OR owner(document)
      OR viewer(parent(document))

can_edit(document)
    = editor(document)
      OR owner(document)

can_manage_sharing(document)
    = owner(document)

can_delete(document)
    = owner(document)
```

These are conceptual expressions. Relations accepting usersets must be resolved over the corresponding member sets. For example, `viewer(parent(document))` can include people who receive viewer on the folder via a group.

This model inherits only read permission from the folder. It does not inherit edit, share-management, or delete permissions. The name “parent folder” does not automatically apply every permission on the parent down to the child.

An additional assumption for the example is that the people considered satisfy account and tenant scope conditions. The lesson has not yet added public links or expired grants to these expressions.

### 5.3. Viewing Permission-Granting Paths

```mermaid
flowchart LR
    Lan["Lan"] -->|owner| Doc["Document D-108"]
    Bao["Bảo"] -->|"direct viewer"| Doc
    Minh["Minh"] -->|member| Platform["Group Platform"]
    Linh["Linh"] -->|member| Platform
    Platform -->|"editor via userset"| Doc
    Ha["Hà"] -->|member| Audit["Group Audit"]
    Bao -->|member| Audit
    Audit -->|"viewer via userset"| Folder["Folder Architecture"]
    Folder -->|"inherits read access"| Doc
```

The diagram interprets permissions in the direction users receive access on the resource. When storing tuples, the parent relation still sits on the document object as shown in the data.

### 5.4. Effective Permissions

| User | Read | Edit | Manage Sharing | Delete | Permission Source |
| --- | --- | --- | --- | --- | --- |
| Lan | Yes | Yes | Yes | Yes | Direct owner |
| Minh | Yes | Yes | No | No | Editor via Platform |
| Linh | Yes | Yes | No | No | Editor via Platform |
| Hà | Yes | No | No | No | Inherited from folder via Audit |
| Bảo | Yes | No | No | No | Direct viewer and path via Audit |
| Vy, no qualifying relations | No | No | No | No | No qualifying allow path |

The table describes only D-108 and the example's policy. Minh being able to edit D-108 does not mean Minh can edit every document belonging to Acme.

## 6. Usage Permission and Re-Sharing Permission Must Be Distinguished

An editor may need to edit content without bringing new people onto the document. If an application defaults to “anyone who can edit can share”, access scope can widen beyond the owner's expectations.

In the section 5 model:

```text
can_edit ≠ can_manage_sharing
```

Minh cannot add Vy as viewer even though Minh has editor. Lan can manage sharing because Lan is owner under this policy.

Another application might allow editors to share. In that case, additionally define:

- Which roles can an editor grant?
- Can they grant permissions equal to or higher than their own?
- Can they create public links?
- Can they share with external guests?
- When the grantor's permissions are revoked, do grants they created remain?

The final question has no single answer across all products. A grant can exist independently once created, or depend on a delegation chain. The system must choose semantics and store enough information to enforce them.

Do not derive sharing permission from an integer comparison such as `roleLevel >= 2` if share management does not actually sit on the same linear hierarchy. The editor role and access-manager role can have non-nested permission sets.

Ownership transfer capability also needs its own permission and workflow. Being able to add viewers does not automatically allow adding a new owner or turning oneself into owner.

## 7. Backend Flow for Granting Sharing Permissions

### 7.1. Checking Grantor and Recipient

A direct sharing flow can be described as follows:

```text
actor = authentication.requireVerifiedPrincipal()
resource = documentRepository.findMetadata(documentId)

requireResourceExists(resource)
requireAllowedTenantContext(actor, resource)

authorization.require(
    subject = actor.canonicalSubject,
    permission = "can_manage_sharing",
    resource = resource.canonicalObject
)

recipient = identityDirectory.resolveRecipient(recipientReference)

sharingPolicy.validate(
    actor = actor,
    resource = resource,
    recipient = recipient,
    requestedRole = requestedRole,
    expiresAt = expiresAt
)

grant = sharingService.createOrUpdateGrant(...)
recordAuditEvent(grant, actor)
returnConfirmedGrantState(grant)
```

This is pseudocode describing responsibilities, not SDK calls. In implementation, preserve invariants against concurrent changes and handle failures across write steps.

The grantor having `can_manage_sharing` is a necessary condition in the example, yet does not replace business restrictions. For instance, a document classified as forbidding external sharing still must reject outside guests even when the actor is the owner.

### 7.2. Do Not Let Clients Write Arbitrary Relationships

A client can request sharing with someone as viewer. The backend must map that request to permitted relations rather than accepting arbitrary `object`, `relation`, `subject` fields from the client and writing them straight into the engine.

Without controls, someone with edit permission could submit an owner tuple, or swap the resource ID to a document they do not manage.

APIs must also guard fields affecting inheritance, such as parent folder. Changing parent can open access to an entire group without creating a new viewer grant on the document.

### 7.3. Invitation Notification Differs from Permission Confirmation

Successfully sending an invitation email does not prove the grant was persisted. Conversely, an email send failure does not necessarily mean the recipient lacks permission if the grant was already created.

Distinguish invitation status, grant status, and effective permission decision. If the workflow requires the recipient to accept the invitation before accessing, that condition must be enforced rather than only displayed in the UI.

## 8. Inheritance and Sharing Scope Must Be Explained Clearly

### 8.1. Sharing a Folder Can Affect Present and Future Resources

When a folder is shared and the model lets children inherit, documents added later can automatically receive a broader reader set. The grantor must understand that “sharing a folder” may mean more than sharing only the files visible when clicking the button.

Similarly, moving D-108 into a shared folder can change its reader set without modifying D-108's direct grants.

A move policy must consider both operation permissions and access impact: is moving into that container allowed, which permissions will open, and is approval needed?

### 8.2. Do Not Assume Deleting Child Permissions Blocks Parent Permissions

If Hà has read access to D-108 only from the Architecture folder, deleting a nonexistent direct viewer grant on D-108 will not change Hà's permissions.

The application might require modifying the grant on the parent or using a specially designed inheritance-restriction mechanism. If the engine supports exclusions, determine whether exclusion applies to the entire allowed set or only one branch.

Never assume all products share identical semantics. For example, Drive API documentation describes permissions propagating down to child objects and specific constraints when reducing inherited permissions; this is product-specific behavior, not an automatic property of every ReBAC system. [Source: Google Drive API — Share files, folders, and drives](https://developers.google.com/workspace/drive/api/guides/manage-sharing).

### 8.3. Private Folders Need an Effective Mechanism

Adding a `private=true` field in the database does not automatically change engine outcomes if that field does not participate in policy.

If a document needs to break inherited read permissions while remaining inside a folder structure for navigation, the model must express that requirement. It may be necessary to separate structural relationships from inheritance relationships, or use an explicit restriction mechanism.

Users need to see direct permissions, group permissions, and container permissions to understand why a resource remains shared.

## 9. Link Sharing: Know What the Link Means

### 9.1. Links That Only Locate a Resource

A URL such as:

```text
https://app.example.test/documents/D-108
```

may only help users find the right document. The backend still requires authentication and permission checks on D-108. Sending this URL to Vy does not grant access if Vy is not in the allowed set.

In this design, revoking Bảo's grant does not necessarily require changing the URL. What must change is authorization data and decisions.

### 9.2. Links Requiring a Matching Identity

An invitation link may require signing in as the exact recipient before use. The invite code only leads into the acceptance workflow, while the backend still must verify identity and invitation conditions.

Do not turn anyone holding a forwarded email into a verified recipient if business logic requires identity-bound sharing.

### 9.3. Links Carrying Access Capability

A link containing a token can allow whoever holds it to perform an action on a resource. In this case, possessing the token becomes grounds for access, which might not prove who the final user is.

A real-world example is an S3 presigned URL. AWS describes this URL type as a bearer token and limits its permissions by signer, operation, object, and relevant conditions. Recipients must protect the URL as a capability-granting value. [Source: Amazon S3 — Download and upload objects with presigned URLs](https://docs.aws.amazon.com/AmazonS3/latest/userguide/using-presigned-url.html).

For links of this type, the design must define:

- Which exact resource and action does the token permit?
- What expiration and invalidation mechanisms exist?
- Can it be used multiple times?
- Is it bound to a recipient identity?
- Can the URL appear in logs, browser history, or elsewhere?
- If the URL is forwarded, does the system accept the new recipient?

Tokens must be generated and verified with suitable, guess-resistant mechanisms. Do not write full tokens into logs or use sequential IDs as permission-granting secrets.

### 9.4. Public Access Is Not Synonymous with Having a Secret URL

If a resource is already permitted for public access, someone who knows the ID may be permitted to view under public policy. If only token holders may view, token exposure carries a different meaning from resource ID knowledge.

A wildcard in an engine also needs to be read within its exact scope. OpenFGA has type-bound public access syntax such as `user:*`, representing every object of type user. The application still must decide how to handle unauthenticated users; the wildcard does not describe the entire anonymous HTTP access mechanism on its own. [Source: OpenFGA — Public Access](https://openfga.dev/docs/modeling/public-access).

| Link Type | Primary Access Basis | What to Understand When Forwarded |
| --- | --- | --- |
| Locator URL | Current identity and permissions | URL recipient may not have permission |
| Identity-bound invitation | Matching identity and valid invitation | Forwarding recipient is not automatically the invitee |
| Access-token-bearing URL | Valid token and its conditions | Someone else holding the token can use it |
| Public resource URL | Public policy | Set of permitted users is already very broad |

## 10. Time-Bounded and Conditional Grants

A grant for a review round might be valid only for a time window:

```text
grant is valid if:
    status permits use
    AND now >= valid_from
    AND now < expires_at
```

This is an illustrative time convention. The system needs a trusted clock, consistent time zones when storing, and clear expiration boundaries.

Having an `expires_at` column is not enough. Access decisions must check this condition, or authorization data must be updated by a mechanism meeting expiration requirements.

If only a nightly job deletes expired grants, users can continue accessing past expiration until the job runs. Evaluate whether that window is acceptable to the business.

OpenFGA supports conditional relationship tuples to combine relationships with conditions such as a time window. That mechanism still requires a model declaring the condition and appropriate evaluation context facts. [Source: OpenFGA — Conditions](https://openfga.dev/docs/modeling/conditions).

A grant's expiration is not necessarily the expiration of every permission that person holds. If Bảo's direct viewer expires while Audit membership remains, Bảo can still read D-108 through the folder.

Caches must also respect expiration. An allow decision cached longer than the grant window can continue allowing access after the condition has expired if unhandled.

If a user is downloading a file or maintaining a collaboration connection when a grant expires, define re-check timing. Grant termination does not automatically guarantee canceling every previously authorized data stream.

## 11. Sharing with External Guests

### 11.1. Resource Permissions and Tenant Membership Are Two Distinct Layers

Acme can invite an external specialist to view D-108 without giving that person access to the entire workspace.

A design can create a guest identity and a viewer grant on that exact document. Permissions like listing users, viewing all projects, or browsing the root folder still require separate policies.

Do not add guests into a broad employee group just to make view permission on one document work.

### 11.2. Do Not Treat Email Domain as Sufficient Proof

An email string with a company domain does not prove the account belongs to the organization in the sense the application needs. Identity source, verification status, and tenant mapping must be controlled.

If the recipient changes email, the grant needs to stay attached to the right stable identity or be handled via a defined transition workflow. Do not transfer permissions to someone else merely because an address is reused.

Pending invitations also need to be separated from activated permissions. Define who can accept and whether creating a new account causes an invitation to auto-bind to the right person.

### 11.3. Blocking or Allowing Cross-Tenant Must Be an Explicit Policy

A tuple linking an Acme resource to a Beta group can open access if the engine allows that relationship type. A resource name containing `acme/` does not block cross-tenant links on its own.

For resources forbidding external organization sharing, checks must be enforced in the backend at the permission-granting workflow and any flows capable of creating equivalent permission paths. Disabling an “invite outsiders” button is insufficient if the grant-writing API still accepts outsiders.

If the system permits cross-tenant collaboration, restrict resources, permissions, durations, and who can manage grants. Even a document owner does not automatically get to bypass every organizational policy applying to that document.

## 12. Every Resource Use Still Requires the Right Permission Decision

Sharing is an operation creating or modifying access grounds. When the resource is used, the backend still must enforce the corresponding decision.

```text
principal = authentication.requirePrincipal()
resource = documentRepository.resolveDocument(documentId)

decision = authorization.check(
    subject = principal.canonicalSubject,
    permission = "can_read",
    object = resource.canonicalObject
)

if decision is not ALLOW:
    stopWithoutReturningProtectedContent()

return documentRepository.readContent(resource.id)
```

This is pseudocode for an authenticated document-read flow. Public or token-link flows establish access grounds differently yet still need to bound the exact resource and action.

Enforcement points must also cover:

- Content viewing, previews, and thumbnails.
- Downloading attachments and exports.
- Editing, commenting, deleting, or making copies.
- Search APIs and document lists.
- Background jobs executed upon user request.
- Collaboration channels or long-lived connections if present.

Never return sensitive document titles, snippets, or total counts to the user and hide them only in the UI. Permissions for primary content and secondary metadata must be designed consistently.

OWASP recommends checking permissions on every relevant request, applying least privilege, and denying without valid allow grounds. In a sharing system, these principles must be enforced where the backend actually returns data or performs actions. [Source: OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

Deny decisions and infrastructure errors should be logged separately for operations. For the protected read flow in this example, timeouts must not serve as a reason to skip checks and return documents.

## 13. Revoking Shares: Check Effective Permissions After Changes

### 13.1. Case Where Bảo Has Two Read Paths

In the section 5 example, Bảo reads D-108 via:

```text
Path A:
Bảo → direct viewer of D-108

Path B:
Bảo → Audit member → Architecture folder viewer
    → inherited read permission on D-108
```

Lan deletes Bảo's direct viewer grant. Path A vanishes, yet path B remains. The backend continuing to let Bảo read is the right outcome under the current model.

Therefore, the UI should not report “Bảo has lost access” merely because one grant was deleted. It can accurately report that the direct grant was revoked and access through Audit remains.

### 13.2. Revoking All Access Requires Knowing Blast Radius

To stop Bảo from reading D-108, the administrator must decide how to handle path B:

- Removing Bảo from Audit can affect every resource shared with Audit.
- Revoking Audit's viewer on the folder can affect every Audit member.
- Moving or changing the inheritance model can affect many people on the document.
- A dedicated restriction mechanism, if designed, needs clear semantics.

Do not alter organization-wide membership just to address one document if that blast radius does not match intent.

In a model with multiple allow paths, adding a deny or exclusion must also be placed carefully. Excluding someone from the direct viewer branch does not necessarily block editor or inherited branches.

### 13.3. Distinguishing Persisted Change from Taking Effect

A revocation flow may pass through milestones:

```text
Revocation request accepted
    → source grant updated
    → authorization data synchronized
    → related caches or replicas updated
    → new access attempts receive the corresponding decision
```

The exact order and number of steps depend on architecture. The system must define which milestone counts as revocation complete.

If security requirements demand fast effect, design for that latency. Simply adding a “Revoke” button or a database status flag does not ensure every access point already uses new data.

### 13.4. What Cannot Be Revoked Merely by Deleting a Grant

Revoking a grant does not delete downloads, screenshots, or copies a user already obtained. Nor does it automatically invalidate a capability issued in another storage system.

If the application issues signed file download URLs, understand the URL's lifetime and revocation mechanisms. Never assume deleting a relationship in ReBAC is immediately known by the storage system.

With content caches or CDNs, ensure protected data is not served as public content after permission changes. API permission controls and content-delivery configurations must align.

## 14. Concurrency, Synchronization, and Grant Sources

### 14.1. Avoiding Overwriting Another Administrator's Changes

Lan and another authorized administrator might open the sharing dialog simultaneously. If both re-submit the entire grant list from an old snapshot, the later update can wipe out the earlier update.

Per-grant operations, version checks, or suitable conflict mechanisms can be used. A UI showing the updated list after saving should also read the state confirmed by the system.

For critical operations, handle cases where the grantor's permissions were revoked between check time and write time. Protection methods depend on where data is stored and which invariants the system must keep.

### 14.2. Two Data Stores Do Not Automatically Form One Transaction

The application might store sharing grants in a database while the engine holds tuples. When one side succeeds and the other fails, UI and authorization decisions can diverge.

A sync mechanism with retries, idempotency, and reconciliation helps handle errors. If using an outbox, understand it supports reliable change delivery without making decisions in two systems flip instantaneously together.

For granting, the system can hold an inactive state until sync succeeds. For revocation, choose how to satisfy protection requirements during the window before convergence.

### 14.3. Multiple Sources Can Create the Same Permission

Bảo might be granted viewer by a project workflow and by an audit workflow. If both collapse into an identical tuple without storing provenance, deleting one workflow's grant can delete the grounds of the other workflow too.

The system must choose a representation capable of maintaining each source's lifecycle, such as a grant ledger or suitable intermediate relationships. It is not always necessary to put all audit metadata into the engine, yet its governance meaning must not be lost.

Conversely, once a grant source is revoked, data derived from that source should not remain as a permanent direct grant.

## 15. Displaying Permissions and Auditing Shares

A useful sharing dialog should help users distinguish at least:

```text
Bảo
  Direct viewer: granted by Lan
  Inherited viewer: via Audit group and Architecture folder

Minh
  Editor: via Platform group
```

Do not display “viewer” as though it were the sole permission path when the user also holds editor via a group. Downgrading a direct grant to viewer also does not reduce edit rights if the editor branch persists.

The list of shared users can itself be sensitive data. Someone allowed to read a document is not necessarily allowed to see full memberships of related groups or other guest identities.

Administrative logs should help answer:

- Who requested granting, modifying, or revoking permission?
- Which resource and recipient were involved?
- Which grant, source, or scope changed?
- What were the permissions or expiration before and after?
- Is the change complete or pending synchronization?
- Which correlation ID tracks the event for investigation?

Do not write link tokens, credentials, or full document content into admin logs. When tracking a link, use an appropriate link identifier rather than storing the link secret.

With a large group, adding a member can open access across many resources without changing any per-document grant. Auditing therefore must cover membership and container relationships as well, not just clicks of the Share button on individual documents.

## 16. Maintaining Sharing Across Resource and Identity Lifecycles

### 16.1. Users Leaving a Project or Organization

Examine memberships, direct grants, guest access, sessions, and related tokens together. Deleting a single group membership may not remove every access path.

If documents are owned by an individual leaving the organization, an appropriate administrative-responsibility transfer workflow is needed. Important resources should not lose management just because the account creator was deleted.

### 16.2. Resources Being Archived, Moved, or Deleted

An archived status does not automatically mean read or edit permissions changed. If archived documents must become read-only, that condition must participate in action decisions.

When moving, re-evaluate permissions from old and new containers per the model. When deleting, ensure IDs are not reused such that a new resource accidentally receives old grants.

Copies and exports can have their own lifecycles. A “delete original document” policy does not guarantee every derivative was deleted unless the product manages them.

### 16.3. Periodic Reviews

A grant appropriate at project kickoff may no longer be needed after the project finishes. Reviews should rely on purpose and ongoing need, not solely whether the user recently opened the document.

Common areas to review include external guests, active links, broad edit rights, and groups whose membership has changed. A user not accessing recently does not prove a grant is invalid; it is just one input aiding review.

## 17. Self-Check Scenarios

The following scenarios use D-108's policy from section 5; they are reasoning exercises, not reports from running tests on a service.

| Scenario | Expected Outcome or Point to Verify |
| --- | --- |
| Minh edits D-108 | Allowed via Platform editor |
| Minh adds Vy as viewer | Denied because Minh lacks can_manage_sharing |
| Hà opens D-108 | Allowed to read via folder and Audit |
| Lan deletes Bảo's direct viewer | Bảo still reads via Audit |
| Bảo's direct grant expires | Remaining valid paths still must be checked |
| Vy receives a normal locator URL | No access yet without a qualifying relationship |
| Vy receives a valid bearer link | Usable within link scope if policy permits |
| Document moves into a broadly shared folder | Must evaluate new inherited recipient set |
| Editor adds owner field in content-editing API | Backend must reject out-of-authority permission change |
| Guest invited to read one document | Does not automatically gain tenant-wide permissions |
| Engine times out while reading protected document | Do not return content from a flow lacking an allow decision |
| User downloaded a copy before revocation | Deleting original grant does not delete that copy |

An extension exercise is to allow editors to invite viewers while forbidding inviting editors. Determine which extra parameters or business checks the share-management permission needs, whether grants created by an editor survive when the editor loses permissions, and who can revoke those grants.

Good shared-resource design can explain **where effective permissions come from and which change actually removes them**. Keeping identity, resource, permissions, grant sources, and lifecycles clear allows collaboration to meet business needs while upholding least privilege.
