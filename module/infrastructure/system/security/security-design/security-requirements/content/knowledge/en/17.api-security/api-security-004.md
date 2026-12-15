# Object-level authorization

## 1. What does object-level authorization protect?

Object-level authorization is the process of determining whether a principal is allowed to perform a specific action on a specific object.

In a document management API:

```http
GET /api/documents/8b183981-38d8-44cf-a19e-2a8d57a74d35
```

successful authentication only indicates who is calling. Having permission to call the documents API group also does not prove that person is allowed to read the document with this ID.

The question to answer is:

> Is the user with a valid session allowed to read this specific document, in this tenant, with the current relationship and state?

If the system only checks login and then retrieves the record by ID, a user can access data outside their permitted scope by changing the ID in the request. This class of missing or flawed object-level checks is commonly called Broken Object Level Authorization, abbreviated BOLA. The term IDOR is often used for cases where direct object references are used without proper authorization checks.

In security requirements design, the goal is not merely adding an annotation or middleware. You need to turn ownership relationships, tenant scope, sharing permissions, and business state into enforceable policies with clear acceptance criteria.

### 1.1. An object is not necessarily a database row

Protected objects may include:

- Documents, invoices, orders, or personal profiles.
- Attachments and versions of a document.
- Processing sessions, export jobs, or report outputs.
- A resource collection.
- A nested record under a parent resource.
- A resource referenced in an asynchronous message or job.

An API returning metadata, result counts, or task status can still disclose object information. Do not restrict controls solely to endpoints that download full content.

### 1.2. IDs appear in many places

Object references may reside in:

| Location | Example |
|---|---|
| Path | /documents/{documentId} |
| Query | ?invoiceId=... |
| Request body | documentIds, ownerId, parentId |
| Header per API contract | A resource reference key |
| Query variables | ID in GraphQL variables |
| Message payload | reportId in a background processing request |
| Token or shared link | Reference to a file or task |

Do not protect only routes with familiar path patterns while overlooking IDs in the body or auxiliary APIs.

## 2. Distinguish control layers

### 2.1. Authentication, function-level authorization, and object-level authorization

Three related questions that do not replace one another:

| Control layer | Question | Example |
|---|---|---|
| Authentication | Who is the principal? | Valid token belongs to user U |
| Function-level authorization | Which functions may the principal call? | U may use the document read function |
| Object-level authorization | Which objects may the principal operate on? | U may read specific document D |

A scope like documents:read can be a necessary condition to use the API. It does not automatically state that U may read every document in the system.

Similarly, an editor role does not automatically define data scope. It may be editor for one project, one workspace, or one tenant, rather than a global editor.

### 2.2. Object permissions and property permissions

If a user is allowed to edit a document, they are not necessarily allowed to modify every property of that document.

For example, being allowed to edit title does not mean being allowed to edit:

- tenantId.
- ownerId.
- classification.
- approvalState.
- accessPolicy.
- createdBy.

Object-level authorization decides the ability to act on a resource. Property-level authorization decides which fields may be read or modified in that operation.

The two controls must work together. An API that checks ownership properly yet binds raw JSON directly into the entity can still allow transferring ownership or changing tenant outside the contract.

### 2.3. Validation is not authorization

A valid UUID, well-formed ID, or existing object is a data condition. They do not prove the principal has permission.

Switching sequential IDs to UUIDs reduces the ability to guess certain references. It does not address the fact that an ID already exposed through logs, links, lists, or another user can be used without authorization.

Requirements must treat IDs as references rather than proof of permission, unless the system intentionally designs a capability token with a dedicated security contract.

## 3. Modeling the principal–action–object decision

A decision can be expressed as:

```text
allow(subject, action, object, context)
```

Where:

| Component | Commonly needed data |
|---|---|
| Subject | User or service identifier, membership relationships, granted permissions |
| Action | Read, edit content, delete, share, download, approve |
| Object | ID, tenant, owner, project, status, classification level |
| Context | Active tenant, timestamp, purpose, session state |

Not every system needs all the attributes above. Choose the factors that actually participate in policy, and identify their authoritative sources and freshness.

### 3.1. Simple policy example

Suppose a product has tenant-owned documents:

- Active members may read their own documents.
- Users with permission to read all documents in the tenant may read documents of that tenant.
- Only the owner or a user with permission to edit all drafts may edit draft content.
- No role in tenant A may use that permission for tenant B's documents.
- Approved documents must not be edited via the draft edit action.

This can be written as:

```text
Allow read when:
    subject has document read scope
    AND is an active member of the selected tenant
    AND document belongs to the selected tenant
    AND (is owner OR has permission to read all documents in tenant)

Allow edit draft when:
    subject has document write scope
    AND is an active member of the selected tenant
    AND document belongs to the selected tenant
    AND document is in DRAFT status
    AND (is owner OR has permission to edit all drafts in tenant)
```

Parentheses carry security meaning. If a condition is accidentally written as:

```text
same tenant AND is owner OR has editor role
```

without binding the editor check to the tenant, the last branch can expand permissions beyond the intended scope.

### 3.2. Relationship-based and attribute-based permissions

Common policy models include:

- Ownership: resource belongs to the principal.
- Membership: principal belongs to the resource's group or project.
- Sharing: resource has an explicit grant for the principal.
- Delegation: principal is delegated within a defined duration and scope.
- Attribute-based rules: combining tenant, state, and resource attributes.

Do not pick a model solely for a familiar name. Model business relationships sufficiently to explain why an operation is allowed.

In particular, "admin" must be scoped. Tenant admin, project admin, and platform operator are different permissions. Do not let a generic role string become an exception that bypasses all data boundaries.

### 3.3. Deny by default

When no matching allow rule exists, the decision must be deny.

For example:

- A new action added to an enum is not automatically allowed for every owner.
- Not finding a membership must not be interpreted as default membership.
- Failing to load grants must not imply the resource is public.
- Unrecognized status data must not fall into an allow branch.

This must be reflected in code structure and dependency failure handling.

## 4. Tenant boundaries must have a trusted source

### 4.1. Tenant ID from the client is a selection request

The client may send tenantId in the path or header to pick the active workspace. That value only expresses a selection preference; it does not prove the user is a member.

The system needs to:

1. Authenticate the principal.
2. Verify the principal has an allowed relationship with the selected tenant.
3. Build a trusted tenant context for downstream processing.
4. Retrieve resources strictly within that scope.
5. Apply subsequent object- and action-level conditions.

If tenant comes from a token, you still need to establish who issued the token, which audience is accepted, and how permissions can become stale. An unverified claim cannot serve as a basis for authorization.

### 4.2. Do not trust permission attributes in the body

A client may send:

```json
{
  "documentId": "6b93d41c-2eaa-4d84-8acd-0d9552072b32",
  "tenantId": "tenant-b",
  "ownerId": "current-user",
  "isAdmin": true
}
```

The system must not use client-declared tenantId, ownerId, or isAdmin as truth about an existing object.

Attributes used for decisions must come from authoritative sources: authentication context, membership records, and stored resource records. If an API allows requesting an ownership transfer, that must be a separately controlled action rather than a free-form field update.

### 4.3. Tenant boundaries must persist throughout the flow

One service layer checking tenant while another repository loads files by global ID can break the control.

Boundaries must exist even when:

- Loading the primary document and attachments.
- Searching, counting results, or exporting.
- Running background jobs.
- Using caches.
- Sending events to other services.
- Accessing object storage by internal key.

You do not necessarily pass tenantId through every function as an arbitrary string. You can use a context or a verified data type, provided provenance and scope are never lost.

## 5. Where should enforcement points live?

### 5.1. The gateway does not know all object attributes

A gateway can validate tokens, restrict called APIs, and apply broad policies. However, it usually lacks the current state of individual documents, project memberships, or sharing grants.

Therefore, checking scopes at the gateway does not replace authorization checks at the resource-owning service.

Conversely, checks in the service do not make authentication and input controls at the HTTP boundary unnecessary. Each layer needs defined responsibilities.

### 5.2. Query within permitted scope

Data loading can incorporate the tenant boundary:

```sql
SELECT id, tenant_id, owner_id, status, title
FROM document
WHERE tenant_id = :trusted_tenant_id
  AND id = :document_id;
```

tenant_id in the condition must come from the verified context, never raw from the body.

This query enforces cross-tenant isolation, but is insufficient for a policy of "owner only or read-all permission." Subsequent conditions must still be evaluated, or the entire permitted scope expressed directly in the query per the design.

Example for a simple owner-only policy:

```sql
SELECT id, title
FROM document
WHERE tenant_id = :trusted_tenant_id
  AND owner_id = :authenticated_user_id
  AND id = :document_id;
```

Each example reflects a different policy. Do not blindly add owner_id to every query if the product supports sharing or project-level permissions; doing so can break legitimate functionality.

### 5.3. Scoped repositories and explicitly named policies

Two approaches often pair together:

- The repository scopes by tenant and part of the access boundary.
- The policy checks the specific action on the loaded data.

The benefit is reducing accidental global resource fetches while keeping business policy readable.

A shared findById helper can easily be called mistakenly from a new path. Names like findInTenant or findVisibleToSubject help express the contract, yet a function name does not guarantee the query is right; the implementation must still enforce the published conditions.

### 5.4. Do not rely on UI checks as the final authority

Hiding a delete button aligns the UI with permissions, yet a client can craft requests directly. The API must verify independently on the server for each operation.

A filtered list does not prove the detail endpoint is safe. Users can learn IDs from another source.

## 6. Java example: explicit principal, action, and scope policy

The example below illustrates a pure policy using records in Java 17 or later. Membership and Document must be loaded from authoritative sources; requests must not construct these objects from client-sent permission attributes.

```java
import java.util.Objects;
import java.util.Set;
import java.util.UUID;

public final class DocumentPolicy {
    public enum Action {
        READ,
        EDIT_DRAFT
    }

    public enum Status {
        DRAFT,
        APPROVED,
        ARCHIVED
    }

    public record Subject(
            UUID userId,
            UUID activeTenantId,
            Set<String> scopes
    ) {
        public Subject {
            Objects.requireNonNull(userId);
            Objects.requireNonNull(activeTenantId);
            scopes = Set.copyOf(scopes);
        }
    }

    public record Membership(
            UUID userId,
            UUID tenantId,
            boolean active,
            boolean canReadAllDocuments,
            boolean canEditAllDrafts
    ) {
    }

    public record Document(
            UUID id,
            UUID tenantId,
            UUID ownerId,
            Status status
    ) {
    }

    private DocumentPolicy() {
    }

    public static boolean allows(
            Subject subject,
            Membership membership,
            Action action,
            Document document
    ) {
        if (subject == null || membership == null
                || action == null || document == null) {
            return false;
        }

        if (membership.userId() == null
                || membership.tenantId() == null
                || document.id() == null
                || document.tenantId() == null
                || document.ownerId() == null
                || document.status() == null) {
            return false;
        }

        boolean validMembership =
                membership.active()
                && subject.userId().equals(membership.userId())
                && subject.activeTenantId().equals(membership.tenantId());

        boolean sameTenant =
                subject.activeTenantId().equals(document.tenantId());

        if (!validMembership || !sameTenant) {
            return false;
        }

        boolean owner = subject.userId().equals(document.ownerId());

        return switch (action) {
            case READ ->
                    subject.scopes().contains("documents:read")
                    && (owner || membership.canReadAllDocuments());

            case EDIT_DRAFT ->
                    subject.scopes().contains("documents:write")
                    && document.status() == Status.DRAFT
                    && (owner || membership.canEditAllDrafts());
        };
    }
}
```

Key takeaways:

- The same-tenant condition is evaluated before any allow branch.
- Membership must match both user and context tenant.
- Permission to read all does not imply permission to edit all.
- Edit permission also depends on DRAFT status.
- There is no blanket allow branch simply because the caller holds some role.
- Missing required data leads to denial.

This policy is only an example for the stated rules. It does not model sharing, delegation, document classification, or platform operator permissions. If the product requires those capabilities, add explicitly scoped rules rather than opening a generic bypass branch.

### 6.1. Illustrative service flow

```text
readDocument(authenticatedContext, requestedDocumentId):
    subject = extract verified principal and tenant from context

    membership = load current membership of subject
    document = repository.findInTenant(
        subject.activeTenantId,
        requestedDocumentId
    )

    if document not found:
        return resource unavailable error per contract

    if policy denies READ:
        return resource unavailable error per existence-hiding policy

    return DTO containing only readable fields
```

A DTO is necessary because a readable object may still contain properties meant only for another group. Object policy and response field selection must be consistent.

### 6.2. Do not let callers bypass the policy

If controller A calls a policy-enforcing service while controller B calls the repository directly, the boundary becomes fragmented.

Design should specify:

- Which entry points must pass through the controlled service.
- Which internal tasks have different permissions and why.
- How background jobs or message consumers obtain context.
- How to prevent a global resource-loading helper from being mistakenly used for user requests.

A generic annotation can assist enforcement, but you must verify whether it actually evaluates the object and action or merely checks a role.

## 7. Preventing mismatch between check and update

### 7.1. TOCTOU in permissions and state

TOCTOU is the gap between time of check and time of use. For example:

1. The service loads a document in DRAFT state.
2. The service confirms the user may edit.
3. Another request approves the document.
4. The first request writes content even though the state has changed.

Similarly, ownership or grants can be revoked between the two steps.

Requirements must specify which conditions must remain valid at commit time and an appropriate enforcement mechanism.

### 7.2. Enforcement mechanisms

Depending on the system, you can use:

- Transactions with appropriate locking on the object.
- Optimistic locking using version.
- Conditional updates in the statement.
- Re-verifying relevant attributes at the commit boundary.
- A consistency model for permissions and state with a published latency bound.

Example update restricted to the owner of a draft:

```sql
UPDATE document
SET title = :new_title,
    version = version + 1
WHERE tenant_id = :trusted_tenant_id
  AND id = :document_id
  AND owner_id = :authenticated_user_id
  AND status = 'DRAFT'
  AND version = :expected_version;
```

If the updated row count is 0, the service must not treat the operation as successful. It must handle it per the appropriate error contract.

This statement does not check current membership and does not support tenant-wide editors. It illustrates a narrow policy, not a query to copy unchanged into every system.

Locking one document row also does not automatically lock grants or memberships stored elsewhere. Permission consistency must be designed across all data participating in the decision, not solely the primary record.

### 7.3. Side effects must also follow controls

Do not send emails, generate download links, publish success events, or write external data before permissions are confirmed.

For multi-step operations, define transaction boundaries and ensure side effects emit only after valid changes commit. A denied response that still generated an export file remains a requirement violation.

## 8. Collections, bulk operations, and nested resources

### 8.1. List APIs must return only the permitted scope

For:

```http
GET /api/documents
```

do not load all documents and filter after pagination. That approach can cause:

- Incomplete and unstable pages.
- Result totals disclosing unauthorized documents.
- Sensitive data passing through caches or mappings before being filtered out.
- Poor performance when most data falls outside the access scope.

Incorporate permitted scope into the query or search mechanism before computing pagination, counts, and aggregates, per the functional contract.

If there is a case for returning only a public statistic, that must be a separately modeled permission, not a byproduct of a global counter.

### 8.2. Bulk APIs need an explicit error policy

Example:

```http
POST /api/documents/bulk-archive
Content-Type: application/json

{
  "documentIds": [
    "e3b8361a-b663-4a81-ae6c-8fedfa0c47fe",
    "a7ea694d-1b15-47f3-a6c1-33e71f577a42"
  ]
}
```

The system must verify permissions for every object, not just the first element.

Choose a contract:

| Contract | Behavior |
|---|---|
| Atomic | One unauthorized object prevents the entire operation from changing data |
| Partial result | Each object has its own outcome; only authorized objects are affected |

Either may fit depending on the business domain. Requirements must clarify handling for nonexistent IDs, unauthorized IDs, duplicates, maximum count, and response structure.

With partial results, per-ID error info must not disclose existence or metadata violating policy. With atomic behavior, do not update partially and then return a generic error.

### 8.3. Child resources must match parent resources

For:

```http
GET /api/projects/{projectId}/documents/{documentId}
```

verify that:

- The caller has permission to perform the action in the project.
- The document actually belongs to the referenced project.
- Both document and project belong to the valid tenant scope.
- Document-specific conditions are also satisfied.

Checking permission only on the project and then loading documentId globally is insufficient. A caller could pair an allowed project with a document from another project.

A query scoped by tenant, projectId, and documentId can enforce the relationship check. Sharing or state rules must still be applied per policy.

### 8.4. Files, versions, and exports

Permission to read a document does not automatically cover every version, attachment, or export format. Define permission inheritance explicitly.

An export task involves at least two objects of concern:

1. The data scope included in the export.
2. Who may view or download the task and resulting artifact.

Someone who cannot read the underlying data must not obtain it by accessing a jobId or result file path.

## 9. Caches, background processing, and time-varying permissions

### 9.1. Caches must preserve access boundaries

Caching keyed solely on documentId can return content generated for another user if content or response fields depend on permissions.

Requirements must distinguish:

- Internal data caches prior to authorization.
- Allow/deny decision caches.
- Response caches already projected by caller.
- CDN or proxy caches at the HTTP boundary.

Each type has different keys, TTLs, and invalidation policies. Data retrieved from cache still requires authorization checks if that cache does not carry equivalent access guarantees.

When caching decisions, keys may need subject, tenant, action, object, and permission version. Do not treat this list as the sole formula; base it on the factors actually participating in policy.

### 9.2. Permission revocation needs an effective latency bound

A member removed from a project may still have active tokens, cached entries, or queued tasks.

Requirements must specify:

- Maximum time for a permission change to take effect.
- Which data needs re-reading or invalidation.
- How in-flight requests are handled.
- How previously issued download links are handled.
- Policy for jobs already created but not yet executed.

You cannot claim "instant revocation" if the architecture uses a multi-minute permission cache with no invalidation mechanism.

### 9.3. Asynchronous jobs must not inherit implicit global permissions

When a user requests an export:

```text
HTTP request → queue → export worker → object storage
```

specify whether the job runs on behalf of the user or under a system privilege for a dedicated purpose.

If running on behalf of the user, there must be a way to bind subject, tenant, scope, and action. Workers must not trust arbitrary ownerId or tenantId in the message as proof of permission.

Also choose a timing policy:

- Permissions verified at job creation.
- Permissions re-verified at execution time.
- Permissions re-verified when downloading results.
- Or a time-bounded permission snapshot model with clear business justification.

These choices have different impacts when permissions are revoked. Do not let behavior depend randomly on queue processing speed.

## 10. Responses and authorization logs

### 10.1. 401, 403, and 404

At the design level:

- 401 maps to missing authentication or unaccepted authentication credentials.
- 403 is typically used when the principal is identified but lacks permission for the operation.
- 404 may be used to avoid disclosing the existence of out-of-scope resources.

The specific policy must align with the HTTP contract and information disclosure model of the API. Not every system must return the same code for every denial type.

If masking existence with 404, responses should not contain the document name, owner, or actual tenant. Do not let the "not found" and "exists but forbidden" branches differ noticeably through unnecessary error content.

Processing time can also create a disclosure channel. Assess this according to sensitivity, without promising identical response times solely because status codes match.

### 10.2. Clients receive concise errors; the system retains internal reasons

A public response might be:

```json
{
  "code": "RESOURCE_NOT_AVAILABLE",
  "message": "Resource is unavailable.",
  "requestId": "req-example-004"
}
```

Internal logs can record reason codes for investigation:

```text
action=DOCUMENT_READ
decision=DENY
reason=TENANT_SCOPE_MISMATCH
subject=<internal-subject-reference>
requestedObject=<controlled-reference>
requestId=req-example-004
```

Do not log raw access tokens, credentials, document contents, or unnecessary personal data. Object IDs and subjects must also be protected per logging policy rather than treated as public data by default.

### 10.3. Logging does not replace blocking access

Recording a deny event after the response has already returned content is too late. The mandatory condition is zero unauthorized data or side effects; logs only provide evidence and operational support.

## 11. Verifiable requirement specification

### 11.1. From vague statements to explicit rules

Vague statement:

> The API must check permissions on documents.

Concrete statement:

> For the document read operation, the service must use the principal from the authentication context and the verified tenant. The document must only be returned if it belongs to that tenant, the principal holds an active membership, has read scope, and is the owner or holds an appropriate read grant. Client-declared ID, ownerId, or role in the request must not be used as substitute evidence. Otherwise, return no metadata or content outside the published error policy.

Draft edit requirement:

> The edit content operation must only commit when the principal holds EDIT_DRAFT permission on the document and the status still permits editing at the update boundary. Requests must not change tenant, owner, or approval status via the edit content DTO.

Collection requirement:

> Lists, counts, searches, and exports must apply the same permitted data scope per principal. Totals and aggregates must not compute over out-of-scope resources unless a dedicated statistics permission is specified.

### 11.2. Complete requirement template

```text
Requirement ID: API-OBJ-READ-01
Asset: internal document content and metadata
Principal: authenticated user
Action: READ
Scope: verified tenant
Conditions:
    active membership
    valid read scope
    document belongs to tenant
    ownership or appropriate read grant
Enforcement point:
    document service and scoped queries
Denial behavior:
    error per existence-hiding policy, no content returned
Evidence:
    same-tenant, cross-tenant, and revoked-grant test cases
Owner:
    document service team
```

Identifiers are merely examples for traceability. Systems should follow project requirement conventions and link back to identified risks.

### 11.3. Tracing risks to controls

| Risk | Control requirement | Acceptance evidence |
|---|---|---|
| Swapping IDs to read others' data | Verify ownership or grant per object | Same-tenant user without relationship is denied |
| Cross-tenant access | Bind tenant from trusted context | Same role in tenant A cannot access tenant B resources |
| Mixing mismatched parent and child | Verify parent-child relationship | Document not belonging to project is denied |
| Bulk missing one ID check | Check every element | No out-of-scope object is modified |
| Editing after state changes | Enforce conditions at commit | Concurrency does not modify locked documents |
| Over-privileged export | Bind data and artifact scope | Cannot download data via another user's jobId |
| Stale permissions in cache | Bound revocation latency and invalidation | Permissions lose effect within committed window |
| Response leaks existence | Unified error policy | No unauthorized metadata returned on error branches |

## 12. Acceptance scenario matrix

The scenarios below serve as a test design baseline for implementation, not test results already run on a specific system.

| Principal and object | Action | Expected outcome per example policy |
|---|---|---|
| Owner, same tenant, active membership, sufficient scope | READ | Allow |
| Other user in same tenant, no read grant | READ | Deny |
| Permission to read all documents in current tenant | READ | Allow within that tenant |
| Read permission in tenant A, document belongs to B | READ | Deny |
| Owner, missing required scope | READ | Deny |
| Owner with disabled membership | READ | Deny |
| Owner of draft, all conditions met | EDIT_DRAFT | Allow |
| Owner of approved document | EDIT_DRAFT | Deny per state policy |
| Read-all permission without edit permission | EDIT_DRAFT | Deny |
| Client self-declares ownerId matching user | READ or EDIT | Does not affect authorization basis |
| Existing ID outside permitted scope | READ | Returns neither metadata nor content |
| Allowed project but document belongs to another project | READ | Deny |
| Bulk containing one out-of-scope resource | BULK | Adheres strictly to atomic or partial contract |
| Grant revoked while cached | READ | Denied within published effective window |

### 12.1. Horizontal and vertical checks

Horizontal: two users with the same role but different resources. This is easily missed when testing only admin and user.

Vertical: a lower-privileged principal attempts an action reserved for a higher-privileged principal. Combine both function-level and object-level permissions.

Add tenant and state dimensions to avoid a matrix covering only roles:

```text
subject × action × tenant × relation × object state
```

You do not need to test every Cartesian product mechanically. Select representative cases covering every allow branch, deny branch, and high-risk intersection.

### 12.2. Checking side effects on denial

A 403 or 404 result is insufficient if data already changed.

Observe whether:

- Records were updated.
- Business success events were emitted.
- Files or download links were created.
- Emails or notifications were sent.
- Caches were altered by the unauthorized operation.
- Bulk accidentally updated partially in violation of contract.

Evidence must align with endpoint behavior, not just status codes.

### 12.3. Checking equivalent access paths

A document may be accessed via:

- Detail endpoint.
- Preview endpoint.
- File download endpoint.
- Version history endpoint.
- Search or recent items list.
- Export.
- Background job or shared link.

All paths must enforce corresponding permissions. Do not treat protection of the primary endpoint as proof for the remaining paths.

## 13. Common mistakes

### 13.1. Checking only login

A valid token confirms the principal, not permission on a specific resource. Every operation needs object and action bindings.

### 13.2. Treating UUIDs as authorization

Unpredictable IDs can still be learned or shared. Once an ID is known, permissions must still be verified.

### 13.3. Comparing userId against an arbitrary field

Not every resource belongs directly to one user. Permissions may derive from groups, tenants, or grants. Comparing userId against the wrong relationship can both block legitimate users and permit unauthorized ones.

### 13.4. Trusting tenantId or ownerId in the request

Clients can request a resource, not assert authorization attributes of that resource. Use authoritative records and contexts.

### 13.5. Using an admin role as a global bypass

Roles must have scope, actions, and conditions. Special operational privileges must be modeled, logged, and controlled separately.

### 13.6. Checking after already reading or generating sensitive results

Loading content into responses, generating exports, or triggering side effects before authorization decisions can leak data even if an error is returned later.

### 13.7. Protecting details while overlooking lists and aggregates

Lists, counts, and search results are also data representations. They need the same permission scope or a separately published policy.

### 13.8. Treating service accounts as unbounded authority

Background tasks and internal services also have principals, scopes, and purposes. The absence of an interactive user does not eliminate object boundaries.

## 14. Key takeaways

Object-level authorization answers a concrete question: is this principal allowed to perform this action on this object within the current scope and state.

Good requirements specify permission data sources, tenant boundaries, object relationships, enforcement points, decision freshness, and denial behavior. Scoped queries, explicit policies, and update-time controls turn requirements into actual behavior.

Acceptance evidence must cover both authorized and unauthorized callers, cross-resource and cross-tenant access, collections, bulk operations, child resources, caches, and background processing. A denial response passes only when no unauthorized data or side effects escape the protective boundary.
