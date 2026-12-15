# Resource Ownership — Resource Ownership in Authorization

## 1. What does resource ownership mean in IAM?

**Resource ownership** is the relationship between a resource and a subject recorded by the system as the owner under the business model. The owner may be a user, group, or organization. This relationship is commonly used as an input to access decisions.

For example, a personal document belongs to user A. Policy may allow A to read and edit their own document, while user B lacks that right. In another system, a document belongs to a group and access depends on the user's role within that group.

Ownership in this lesson is a technical concept serving authorization. It does not by itself conclude legal ownership of data, nor does it mean the owner is permitted to perform every operation.

Someone may own a resource yet be barred from deleting it once the resource is locked by a workflow. Someone else may not own the resource yet be granted read or administrative rights within a clear scope. Policy must express those cases rather than relying solely on an ID comparison everywhere.

In an IAM platform, ownership connects an authenticated identity to each protected object. It adds scope to permissions and works alongside RBAC, ABAC, sharing relationships, entitlement lifecycles, and auditing.

After this lesson, learners can:

- Distinguish owners, creators, and subjects with whom a resource is shared.
- Model ownership in a multi-tenant system.
- Enforce per-object permission checks on the backend.
- Protect resource creation and ownership transfer operations.
- Verify the impact of ownership transfer, permission revocation, and resource changes.

## 2. Distinguishing common relationships

| Relationship | Question answered | Example |
| --- | --- | --- |
| Owner | Who does the resource belong to under the business model? | Document belongs to the design team |
| Creator | Who created the record or initiated the operation? | Ingestion bot creates document for the team |
| Assignee | Who is responsible for handling or maintaining the resource? | Agent assigned to handle a ticket |
| Sharee | Who received a specific permission on the resource? | Collaborator granted read access to document |
| Administrator | Who holds administrative rights within a granted scope? | Administrator of tenant A |
| Executing actor | Which identity actually called or ran the operation? | Reporting workload acting on behalf of a user |

Relationships may overlap in a given case, but should not be collapsed into a single field purely for convenience.

For example, an automated report-generation workload should not become the long-term owner of every report by default. A ticket creator is also not necessarily allowed to edit all content once the ticket has been handed off to the support department.

`created_by` typically serves historical auditability. If ownership transfers from A to B, overwriting `created_by` with B loses information about who originally created the resource. Keep separate meanings when the system needs both.

## 3. Data model and tenant boundaries

### 3.1. An illustrative model

```text
resource_id
tenant_id
owner_type
owner_id
created_by
status
version
ownership_changed_at
```

In this model:

- `resource_id` identifies the resource.
- `tenant_id` specifies the organization or customer scope.
- `owner_type` distinguishes whether the owner is a user, group, or organization.
- `owner_id` identifies the owner within the chosen type.
- `created_by` stores the creating actor per audit design.
- `status` and `version` support business controls and concurrent modifications.

Field names are illustrative choices. A system may use a separate relationship table instead of columns directly on the resource, especially when multiple relationship types or co-owners exist.

### 3.2. Do not compare only owner ID

Suppose tenant A and tenant B both have a user with internal number 17. Checking `owner_id == 17` while ignoring scope can mix up identities or resources across the two tenants.

Define ID uniqueness and tenant bindings explicitly. Even when user IDs are globally unique, tenant policy may still be an independent mandatory condition.

In addition, `owner_type=USER, owner_id=17` and `owner_type=TEAM, owner_id=17` are not the same owner. The model must prevent references to the wrong type or an invalid subject.

### 3.3. Use durable identifiers

Display names, emails, or usernames can change or be reused. Important ownership relationships should bind to stable internal identifiers with clear rules when an identity is deleted or disabled.

If someone leaves the organization, recreating a username matching the old one must not let the new person inherit ownership of all prior resources. The system needs a handover or disposition workflow for remaining resources.

## 4. Ownership is a policy condition, not the entire permission

### 4.1. Combining permissions and resource relationships

A policy for editing personal documents may require:

```text
Allow edit when simultaneously:
  - Subject and session are valid.
  - Subject holds document:update permission in the appropriate scope.
  - Resource belongs to a tenant the subject is permitted to access.
  - Resource has owner_type USER and owner_id equals the current subject.
  - Document status permits editing.
```

This is an illustrative policy, not a mandatory rule for every application. It shows that permission answers the operation type, whereas ownership and tenant determine object scope.

Checking only `document:update` lets the user affect any document the endpoint can load. Checking only ownership lets the owner perform an action their role or resource state prohibits.

### 4.2. Sharing and administration need explicit policy branches

A document shared with B for reading does not turn B into the owner. Sharing rights also do not implicitly include editing, deleting, transferring ownership, or re-sharing.

If administrators may access others' resources, that is a defined administrative privilege with its own scope and auditing. Do not add a system-wide `isAdmin` exception in every ownership check without considering tenant boundaries.

For group-owned resources, permissions may depend on group membership and role within the group. Former members who left the group must not retain access merely because they accessed the resource previously.

### 4.3. When data needed to decide is missing

If the owner or required relationship cannot be determined, do not infer everyone may access it. It may be necessary to deny, flag the record for remediation, or apply a separate administrative branch per policy.

OWASP recommends deny by default and checking permissions on every request. Reference [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

## 5. Ownership and direct object access vulnerabilities

### 5.1. An identified resource is not necessarily an authorized one

An endpoint `GET /documents/{documentId}` must know whether the caller is permitted to read that specific document. The fact that the caller logged in or can open the documents screen does not answer that question.

If the backend receives an ID, loads the resource, and returns it without object-level checks, IDOR or broken object-level authorization can occur. OWASP describes BOLA as failing to verify permissions on the requested object, distinct from whether the caller may use the feature at all. See [OWASP API1:2023 — Broken Object Level Authorization](https://api-security.owasp.org/editions/2023/en/0xa1-broken-object-level-authorization/).

Ownership is one way to model object scope, though not every policy is owner-only. For shared, group, or organizational resources, evaluate the proper relationships instead of forcing a simple user ID check everywhere.

### 5.2. UUIDs and hidden fields do not replace authorization checks

Hard-to-guess IDs reduce enumeration, but callers can obtain IDs through links, notifications, or another legitimate feature. The backend must still deny access if they lack rights on that object.

Likewise, an `ownerId` in a hidden input, query parameter, or JSON body remains client-modifiable data. Never use a client-supplied value as proof that the caller owns the resource.

OWASP advises looking up within the subject's permitted resource set and checking permissions per object; complex identifiers are only a secondary layer. Reference [OWASP IDOR Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Insecure_Direct_Object_Reference_Prevention_Cheat_Sheet.html).

### 5.3. Nested resources

For routes like:

```text
/projects/{projectId}/documents/{documentId}
```

Check both permission on the document and that the document actually belongs to the stated project. Checking only that the user can access `projectId` and then loading `documentId` independently can skip the parent-child binding between the two objects.

Attachments, comments, exports, and older versions of a document must also be modeled. A file-download endpoint must not skip permission checks simply because the file is treated as secondary to the main resource.

## 6. Assigning ownership on resource creation

### 6.1. Creating personal resources

In a personal-document model, the backend can derive the owner from the authenticated principal:

```text
principal = requireTrustedPrincipal()
tenant = requireAuthorizedTenant(principal, requestedTenant)
requirePermission(principal, "document:create", tenant)

document.ownerType = USER
document.ownerId = principal.subjectId
document.tenantId = tenant.id
document.createdBy = principal.actorId
```

This is pseudocode describing responsibilities, not a complete implementation. Principal and allowed tenant must come from trusted sources, not merely renaming request fields.

If the API does not support choosing an owner, exclude owner fields from bindable input or reject them per the API contract. Do not let clients pass extra `ownerId`, `tenantId`, or privileged states and bind them straight onto entities.

### 6.2. Creating on behalf of a group or someone else

An application may allow staff to create a document for a group or another person. In that case, the target owner is part of the request that must be verified, not data trusted simply because it came from a form.

The backend must verify the caller has creation permission in that scope, the target owner exists and is valid, tenant relationships match, and the action stays within delegation bounds. The executing actor is still recorded separately for traceability.

For data-ingestion workloads, determine ownership per approved business rules. Do not automatically assign the service account as owner of every resource merely because it called the API.

## 7. Querying and enforcement on the backend

### 7.1. Java example for personal documents

Suppose endpoint policy permits users to read only personal documents they own within an authorized tenant. Spring Security integration example:

```java
@PreAuthorize("hasAuthority('document:read')")
public DocumentView getOwnedDocument(UUID documentId) {
    var principal = principalContext.requireActiveTenantMember();

    var document = documentRepository
            .findByIdAndTenantIdAndOwnerTypeAndOwnerId(
                    documentId,
                    principal.tenantId(),
                    OwnerType.USER,
                    principal.subjectId())
            .orElseThrow(ResourceNotAccessibleException::new);

    return DocumentView.from(document);
}
```

Dependencies and data types are provided by the application. The example assumes method security is enabled, the method is invoked through Spring's proxy protection, and authorities are mapped from a trusted source. Reference [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html).

`requireActiveTenantMember()` must verify active tenant membership. The repository method shows a query scoped by resource, tenant, owner type, and current subject. `DocumentView` should include only fields the endpoint is allowed to return.

The example does not cover group or shared documents. If the product supports them, extend policies and queries intentionally rather than removing the owner condition as a shortcut.

### 7.2. Conditional updates

An update statement for the personal model can enforce ownership directly at write time:

```sql
UPDATE documents
SET title = :new_title,
    version = version + 1
WHERE id = :document_id
  AND tenant_id = :authorized_tenant_id
  AND owner_type = 'USER'
  AND owner_id = :authenticated_subject_id
  AND version = :expected_version;
```

Principal and tenant parameters must come from a verified context. The statement illustrates object scoping and concurrency control; functional permissions, document state, and other conditions must still be enforced.

Zero updated rows can happen for several reasons: the resource is out of scope, ownership changed, or the version no longer matches. External error responses must follow the API contract while avoiding leaking the existence of unauthorized resources.

### 7.3. All access paths require equal enforcement

Do not check only on the detail screen. Lists, searches, counts, exports, batch updates, file downloads, and admin APIs all need the same appropriate scoping model.

Filtering unauthorized resources after pagination or counting can yield wrong results or leak metadata. Apply conditions when determining the permitted dataset before computing those results.

## 8. Transferring ownership is a privileged operation

### 8.1. Do not bundle into regular updates

Being allowed to edit a title does not mean being allowed to change `owner_id`. If one API binds the whole entity, users can accidentally or intentionally alter authorization relationships.

Design a dedicated ownership-transfer operation when required by business workflows, with clear permissions and conditions. Example:

```text
POST /documents/{documentId}/ownership-transfer
```

This is merely an illustrative endpoint name. The backend must verify the actor, transfer permission, resource scope, and target owner before making changes.

### 8.2. Conditions to consider

An intra-tenant transfer workflow may include:

1. Determine the caller and permitted tenant from trusted context.
2. Check the current resource and ownership-transfer permission.
3. Verify the target owner exists, has a valid type, and is within permitted scope.
4. Check whether the resource state permits transfer or requires additional approval.
5. Update ownership and version safely against concurrency conflicts.
6. Handle derived permissions, caches, and related tasks.
7. Record old owner, new owner, actor, reason, and outcome; notify per policy.

Transferring to another tenant should not be treated as changing a single field. It can involve related records, sharing policies, storage placement, and administrative responsibility. A separate cross-scope transfer workflow is needed if supported.

### 8.3. Are all old permissions lost?

If A loses edit rights because A is no longer the owner, that was an ownership-derived permission. Yet A might retain read rights via a share grant or another role. Conversely, a grant created because A was the owner may need revocation when ownership changes, if policy requires it.

The system must define behavior for each permission source. Do not announce “A no longer has access” simply because `owner_id` changed without checking remaining grants.

Likewise, B becoming owner does not implicitly grant every right. The resource may be locked or some operations may still require separate permissions and re-authentication.

## 9. Inherited relationships and concurrent changes

### 9.1. Child resources and inherited permissions

If a document inherits permissions from a folder, moving the document to another folder can change who has access. If a resource has both its own owner and permissions from a parent group, define how policies combine and take precedence.

For example, moving a file into a shared folder should not silently expose data if the product requires confirming scope changes. Conversely, if that is the designed behavior, UI and backend must accurately reflect the impact.

Do not rely solely on file path or prefix as permission proof if callers can influence paths. Check authoritative metadata and relationships per the storage architecture.

### 9.2. Old decisions can become stale

Suppose a request confirms A is the owner. Before the request writes data, another transaction transfers the resource to B. If the update proceeds solely on the previously read result, A can modify the resource after losing ownership.

Determine which conditions must be verified at the write boundary. Locks, versions, or conditional updates may be used depending on architecture. Checking the resource version catches changes to the resource itself, but does not automatically catch a grant or membership revoked elsewhere.

### 9.3. Caches and derived permission data

A decision cache keyed solely by `resourceId` can serve A's decision to B. A cache keyed only by user and resource without tenant, action, or policy changes can also be wrong.

Cache design must reflect decision dimensions and have invalidation when ownership, membership, or relevant grants change. A TTL bounds staleness, not proof that old rights were revoked immediately.

If resource servers use tokens or snapshots holding stale permission data, understand when they detect ownership transfers. Updating a database does not automatically update every active snapshot.

## 10. Background tasks, download links, and identity lifecycles

### 10.1. Deferred tasks

An export job created while A was owner may run after the resource transferred to B. Policy must specify under which authorization proof the job executes, whether it re-checks permissions, and who may download the output.

Do not use a worker's broad rights to export arbitrary resources by client-sent ID. Distinguish the workload's execution identity from the requester's permissions.

### 10.2. Pre-issued download links

A system may issue time-limited download links based on permissions at issuance time. If ownership changes, whether the issued link still works depends on the storage system's enforcement and revocation design.

Do not claim download access was lost immediately merely because the owner column in the database changed. Define time bounds, revocation mechanisms, or an additional check layer if security requirements demand earlier effect.

### 10.3. Subjects disabled or leaving the organization

Resources may still need to exist when an owner leaves. Offboarding workflows must define which resources transfer to a team, which are archived, and who approves handovers.

Disabling login does not automatically fix all ownership relationships. However, never keep a former employee's account active solely to continue managing resources. Separate the resource lifecycle from personal authentication capability.

If no valid owner remains, do not make the resource public to avoid errors. Place it into a state handled by an authorized role, with clear audit trails and scope.

## 11. Auditing and verification

### 11.1. Tracking relationship changes

Illustrative ownership-transfer event:

```text
event_type: RESOURCE_OWNERSHIP_TRANSFERRED
actor_id: internal-operator-id
resource_type: DOCUMENT
resource_reference: document-204
tenant_id: tenant-a
previous_owner_type: USER
previous_owner_id: subject-a
new_owner_type: TEAM
new_owner_id: team-b
reason_code: APPROVED_HANDOVER
policy_version: document-ownership-v2
result: SUCCESS
correlation_id: opaque-request-reference
```

Metadata serves to explain who changed which relationship. It does not need full document content, cookies, or tokens. Read access and retention for audit events must also be managed.

Beyond transfers, logging significant denials, administrative actions, and sharing changes may be needed. Allow decisions and data-write outcomes are two different states that should remain distinct during investigations.

### 11.2. Scenario matrix

The table below gives implementation verification criteria, not a test run report for an application:

| Scenario | Condition to verify |
| --- | --- |
| A accesses A's resource within valid scope | Allowed per action and policy conditions |
| B holds the same role as A but has no relation to resource | Does not gain permission merely from matching role |
| Resource belongs to another tenant | Cannot cross boundaries by changing ID |
| Client sends arbitrary ownerId when creating personal document | Backend does not treat it as ownership proof |
| Client adds ownerId to title-edit payload | Cannot transfer ownership outside permitted flow |
| ID is a UUID or hard-to-guess link | Object-level permission is still enforced |
| DocumentId does not belong to projectId in URL | Parent-child relationship is not skipped |
| B is only shared read permission | Does not gain edit, delete, or transfer ownership rights |
| Owner attempts to edit a locked resource | State constraint is enforced; owner is not assumed all-powerful |
| Ownership transfer while an old request is writing | Stale decision cannot bypass designed consistency bounds |
| Ownership transfer while A retains a share grant | Access outcome reflects remaining permission sources accurately |
| Lists, counts, attachments, and exports | Consistently protect appropriate scope |
| Group membership revoked | Derived permissions update per designed mechanism |
| Cache holds stale allow result | Does not exceed committed permission validity bounds |
| Job or download link existed before transfer | Behavior matches delegation and revocation policies |
| Owner disabled or deleted | Resource handled per workflow, never made public automatically |

Verification should use test accounts with identical functional roles but different owners, tenants, and sharing relationships. This helps uncover cases where endpoint checks exist while object-level checks are missing.

## 12. Design exercise

A document system has personal documents, team documents, and read-only share links. The document-edit API currently accepts the entire entity, including `tenantId`, `ownerId`, and `title`. A document export job was created before an employee left the company; during handover, the document is transferred to a new team.

Redesign:

1. Which fields describe the owner, creator, and executing actor?
2. Which fields may the client modify through the regular update API?
3. Where does the backend check tenant, ownership, sharing permissions, and resource state?
4. What permissions and conditions does ownership transfer require, plus how are concurrent requests handled?
5. How do old grants, caches, export jobs, and download links take effect after handover?
6. How is a departing user disabled without losing the ability to manage resources?
7. What audit data and test cases prove the relationships are enforced properly?

A useful ownership model preserves relationship semantics throughout the resource lifecycle. Final access rights must accurately reflect subject, action, resource, and current state, even when resources are shared, handed over, or processed via background tasks.
