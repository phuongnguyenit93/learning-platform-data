# Resource and Protected Operation

## Lesson Objectives

In an Identity and Access Management (IAM) platform, the system must know **who is requesting**, **what operation they want to perform**, and **which resource that operation affects**. Identity authentication solves only part of this question. A signed-in user may still not be permitted to read another customer's invoice, export all data, or modify a colleague's permissions.

This lesson focuses on two components of an authorization decision:

- **Resource**: the asset being accessed or affected.
- **Protected operation**: an operation for which the system must check permissions before allowing execution.

After this lesson, you will be able to identify resources at the type, instance, and collection levels; name operations according to business meaning; design permission check points; and spot easily overlooked access paths such as file downloads, batch processing, or background jobs. This serves as the basis for applying RBAC, ABAC, least privilege, and auditing in subsequent IAM topics.

## 1. What is a resource?

**A resource is an object or scope protected by an access policy.** A resource does not have to be a file or a database record.

Examples:

| Context | Resources that can be protected | Related operations |
| --- | --- | --- |
| Task management app | Projects, tasks, attachments | View project, assign task, download file |
| Financial system | Invoices, payments, reports | Read, approve, pay, export report |
| Infrastructure | Virtual machines, databases, secret vaults | Start, query, read secret |
| IAM administration | Accounts, groups, roles, role bindings | Lock account, add member, assign role |
| Operations service | Queues, processing jobs, admin sessions | Submit job, cancel job, revoke session |

The common thread is that a resource has a **defined identity or scope**, operations performed upon it, and rules controlling those operations.

### 1.1. Resource type and specific resource

Distinguish two levels:

- **Resource type**: the kind of resource, such as `invoice`, `project`, or `role-binding`.
- **Resource instance**: a specific object, such as invoice `INV-204` of tenant `tenant-a`.

Permission to operate on a resource type does not suffice to conclude a user may operate on every object of that type.

For example, the accountant role may carry the `invoice:read` permission, yet policy also restricts invoices to the user's tenant. If only the role is checked while the specific invoice is ignored, an accountant could read data belonging to another organization.

### 1.2. Collections and scopes are also resources

A request to create an invoice does not yet have an existing target invoice. A request to list invoices may return multiple objects. Therefore, the resource model must also represent **resource containers**:

```text
tenant-a
└── project-p7
    └── invoices
        ├── INV-204
        └── INV-205
```

In this illustrative model:

- Creating an invoice is checked against the invoice container scope of `project-p7`.
- Reading an invoice is checked against the specific `INV-204`.
- Listing invoices is checked against the collection and filters results according to permissions on the enclosed objects.

Granting access to a parent resource does **not automatically** grant all operations on all child resources. Inheritance relationships must be specified in policy. Being permitted to view a project does not necessarily permit viewing integration secrets or modifying that project's permission settings.

### 1.3. Resources are not identical to database tables

A business invoice may consist of data across multiple tables: header details, line items, taxes, and approval history. The system can still treat all of it as one `invoice` resource.

Conversely, one record may hold multiple data groups requiring different protection. An employee profile contains display name, bank account number, and salary details. Permission to view the profile does not implicitly allow reading every field.

Resource design should follow **data boundaries and business responsibilities**, then map down to the storage model. Using raw table structures directly as the permission model causes permissions to shift with implementation details and may fail to reflect real-world impact.

## 2. What is a protected operation?

**A protected operation is an operation requiring an authorization decision before producing a protected effect.** That effect can be reading data, changing state, consuming resources, or changing access permissions.

Not only write operations need protection:

- Reading salary information can expose sensitive data.
- Downloading reports can exfiltrate an entire department's data.
- Searching can disclose the existence of customers.
- Starting a compute job can incur costs.
- Viewing an administrative membership list can expose privilege structures.

A public operation must also be explicitly defined as public. For example, viewing a product overview page may not require a user identity; that does not turn every API reading product data into a public API.

### 2.1. Distinguishing action from operation execution

In this lesson:

- **Action** is the operation name used in policies, for example `invoice:approve`.
- **Operation** is the concrete behavior the system executes, for example transitioning invoice `INV-204` from pending approval to approved.

One action can be executed through multiple entry points: REST API, GraphQL, admin UI, command line, or background jobs. All entry points must obey the same protection semantics.

Names like `invoice:approve` in this lesson are purely illustrative conventions. There is no mandatory universal action naming syntax across all IAM platforms.

### 2.2. HTTP methods do not fully express business permissions

| Request | Illustrative business action | Why distinguish? |
| --- | --- | --- |
| `GET /invoices/INV-204` | `invoice:read` | Reading a single invoice |
| `POST /invoices/INV-204/approve` | `invoice:approve` | Accepting business accountability |
| `POST /invoices/INV-204/pay` | `invoice:pay` | Can trigger a financial transaction |
| `POST /invoices/export` | `invoice:export` | Extracting a dataset |
| `PATCH /invoices/INV-204` | One or more clearly mapped update actions | Editing a description and changing a payee have different impacts |

Grouping all of these under `POST` or `invoice:write` permission could allow one person to both edit invoice contents and approve and pay that invoice.

CRUD is a useful starting point, but it is not a complete model for every business workflow. Operations such as `approve`, `publish`, `transfer`, `rotate-credential`, `grant-role`, and `revoke-session` typically require distinct semantics.

### 2.3. Choosing meaningful granularity

Split actions when the distinction affects who is permitted to do what. For example, separating `invoice:edit` and `invoice:approve` supports the principle that an invoice creator cannot approve their own invoice.

There is no need to create an action for every SQL statement or internal helper function. Too many actions tightly coupled to implementation details make policies hard to understand and maintain.

A useful action typically has these characteristics:

- Its name expresses a behavior permission administrators understand.
- It has a clear target resource type.
- Its effects and bounds are documented.
- It can be logged to explain an access decision.
- It does not silently include other sensitive behaviors outside its stated meaning.

## 3. What does an authorization decision include?

An authorization request can be described by the model:

```text
authorize(subject, action, resource, context) → decision
```

| Component | Question | Example |
| --- | --- | --- |
| Subject | Who is requesting? | User `user-18`, service `billing-worker` |
| Action | What do they want to do? | `invoice:approve` |
| Resource | Which object or scope is affected? | `INV-204` in `tenant-a` |
| Context | Under what conditions? | Verified selected tenant, session status, authentication level |

A subject can be a human or a workload. A resource can be business data or an IAM object. The same account can act as a subject when sending a request, while serving as a resource when an administrator locks that account.

### 3.1. Authentication is not authorization

Suppose a user signs in via SSO and completes MFA. The system now has stronger trust regarding identity or authentication level, yet it still must check:

- Is the user permitted to approve invoices?
- Are they permitted to approve invoices of this tenant?
- Are they the invoice creator?
- Does the invoice fall within their assigned scope?

Similarly, a valid access token does not automatically prove permission for every resource. The application still must map the permissions or scopes it trusts to concrete actions and objects.

### 3.2. A permission is not just an action name

In practical design, a permission grant typically must specify at least **the action and resource scope**, along with conditions if any:

```text
Allow: invoice:read
Within scope: project-p7 belonging to tenant-a
Condition: requester remains an active member of the project
```

RBAC can supply actions through roles. ABAC can evaluate attributes of the subject, resource, and context. Those mechanisms still require a clear resource and action model to interpret permissions.

The expression below only illustrates the logic of an approval rule:

```text
Can approve if simultaneously satisfied:
  subject is active
  subject has invoice:approve permission in the corresponding scope
  subject holds valid membership in the resource's tenant
  resource belongs to a project scope the subject is authorized to approve
  subject.id differs from resource.createdBy
```

This is not syntax for any policy engine. How allow, deny, and exception rules combine must be clearly defined in the system in use.

## 4. Identifying resources accurately

### 4.1. An ID is an address, not proof of permission

An ID allows locating an object. It does not prove someone knowing the ID has permission to access that object.

Switching from sequential integers to UUIDs may make guessing IDs harder, but it does not replace permission checks. IDs can still appear in URLs, notifications, logs, or shared data.

The following example always requires an object-level permission check, regardless of how `invoiceId` is generated:

```http
GET /tenants/tenant-a/invoices/INV-204
```

The backend must verify the requester's identity, permissions on `INV-204`, and consistency between the tenant in the path and the invoice's actual tenant.

### 4.2. Namespace and tenant are part of identification when needed

If `INV-204` is only unique within each tenant, looking up by `invoiceId` alone lacks context. The logical key must include the tenant:

```text
(tenantId, resourceType, resourceId)
(tenant-a, invoice, INV-204)
```

Another illustrative reference format is:

```text
tenant/tenant-a/project/project-p7/invoice/INV-204
```

This reference string merely helps represent identity and logical location. Containing tenant or project does not make it proof of authorization.

Even if IDs are globally unique across the system, the system still must check tenant scope. ID uniqueness and access permission are two separate properties.

### 4.3. Attributes used for authorization must come from trusted sources

Attributes such as `tenantId`, `ownerId`, `projectId`, `classification`, or `createdBy` can determine permissions. Do not blindly trust them simply because the client sent them.

For example, a user submits:

```json
{
  "invoiceId": "INV-204",
  "tenantId": "tenant-a",
  "ownerId": "user-18",
  "status": "APPROVED"
}
```

This payload is input data requiring validation. It does not prove the invoice belongs to `tenant-a`, the sender is the owner, or the sender has approval rights. For existing resources, the backend must fetch authoritative attributes from the data store or service responsible for the resource.

For new resources, the backend determines the valid creation scope, checks permissions on that scope, and accepts only fields the caller is permitted to set. System-managed values such as creator or approval status must follow separate rules.

Even when attributes reside in a verified token, the application also needs to consider who issued the attributes, what purpose they were defined for, and whether they remain fresh enough for the current decision.

## 5. End-to-end example: protecting invoices in a multi-tenant application

Suppose an application has two organizations, `tenant-a` and `tenant-b`. User Lan is an accountant belonging to `tenant-a`, assigned to project `project-p7`.

The target invoice has server-managed data:

```text
Resource type: invoice
ID: INV-204
Tenant: tenant-a
Project: project-p7
Created by: user-minh
State: PENDING_APPROVAL
```

A simple action table might look like:

| Action | Target resource | Meaning and limits |
| --- | --- | --- |
| `invoice:create` | Project's invoice scope | Create draft within the right tenant and project |
| `invoice:list` | Invoice collection in requested scope | Query records permitted to appear |
| `invoice:read` | A specific invoice | Read fields permitted by policy |
| `invoice:edit-draft` | A specific invoice | Edit permitted fields while still a draft |
| `invoice:approve` | A specific invoice | Approve with separation-of-duties constraint |
| `invoice:pay` | A specific invoice | Request payout per payment workflow |
| `invoice:export` | Invoice collection or report scope | Export data within granted scope |

Do not infer that an action in an earlier row implies an action in a later row. If `invoice:read` is intended to include downloading the invoice PDF, the system must define that explicitly. If the PDF contains additional sensitive data, a separate action may be needed.

### 5.1. Permitted case

Lan requests to read `INV-204`. The server verifies Lan is active, holds read permission in project `project-p7`, has valid membership in `tenant-a`, and the invoice truly belongs to that scope. The returned result contains only the fields Lan is allowed to view.

### 5.2. Changing the ID to another tenant's resource

Lan changes the URL path to an invoice belonging to `tenant-b`. Lan having the accountant role does not suffice to allow the request. The server must block it because the resource lies outside the granted scope.

If the API only checked "logged in" or "has accountant role" and then queried by ID, the object permission boundary was bypassed.

### 5.3. Calling the approval operation directly

The UI does not render an "Approve" button for Lan, yet Lan can still send an HTTP request directly. The server must check `invoice:approve`, resource scope, and the condition that creator differs from approver.

Hiding buttons supports user experience. Effective decisions must be enforced server-side or by a trusted component responsible for protecting the resource.

### 5.4. Both permissions and business validity must be checked

Someone with approval rights still cannot re-approve a canceled invoice. Conversely, an invoice in pending-approval state does not mean everyone may approve it.

- **Permission check**: is the subject allowed to perform this behavior on this resource?
- **Business check**: is this behavior valid given the current data and state?

The two checks may share certain attributes, yet they address different responsibilities. Both must succeed before the effect is committed.

## 6. Placing checkpoints before protected effects

Typical flow:

```mermaid
flowchart TD
    A[Access request] --> B[Verify identity and context]
    B --> C[Determine action and resource scope]
    C --> D[Load trusted resource attributes]
    D --> E[Evaluate permissions]
    E -->|Allow| F[Check business rules and consistency]
    E -->|Deny or unable to determine permissions| X[Stop before protected effect]
    F -->|Valid| G[Execute operation within consistency boundary]
    F -->|Invalid| X
    G --> H[Record required audit outcome]
```

The diagram shows logical responsibilities. In implementation, part of lookup or permission filtering may be folded into data queries. Executing exactly one query per box is not mandatory.

### 6.1. Reading internally for permission checks differs from disclosing data

The backend may need to read `tenantId`, `projectId`, and `createdBy` to decide permissions. This internal read must stay confined to trusted components; it does not permit returning the entire object to the client before checks complete.

Do not send data via responses, events, notifications, or download paths and only check permissions afterward.

### 6.2. Pseudocode for the approval operation

The snippet below describes checking responsibilities, not a complete program or IAM library syntax:

```text
function approveInvoice(request):
    subject = authenticate(request.credentials)
    scope = resolveValidatedTenantContext(subject, request.tenantId)
    action = "invoice:approve"

    begin transaction:
        invoice = loadInvoiceForProtectedUpdate(
            tenantId = scope.tenantId,
            invoiceId = request.invoiceId
        )

        if invoice does not exist:
            return responseAccordingToDisclosurePolicy()

        decision = authorize(
            subject = subject,
            action = action,
            resource = trustedAttributesOf(invoice),
            context = trustedContextOf(request, scope)
        )

        if decision is not ALLOW:
            recordAccessOutcomeWithoutSensitivePayload()
            stopWithoutChangingInvoice()

        require invoice.state == PENDING_APPROVAL
        require subject.id != invoice.createdBy

        saveApprovedStateWithConsistencyCheck(invoice, subject.id)
        recordSuccessfulApprovalReliably()
    commit transaction

    return permittedResponseFields()
```

Points to understand:

- `request.tenantId` is the requested scope; `resolveValidatedTenantContext` must verify the subject's membership within that scope.
- `action` is determined by the operation the server is processing. Clients must not pick a weaker action to be checked in place of the actual behavior.
- Resource attributes come from trusted data, not from client-declared fields.
- When there is no allow decision, the operation stops. Authorization service errors must not turn into granted access.
- Error response details depend on protocol and information disclosure policy; not every stopped condition necessarily returns the same HTTP status code.
- Transactions, locks, or version checks must match the data the system actually manages.

### 6.3. Gap between check and use

If permissions are checked against stale data, and then a modified resource is used, the initial decision may no longer hold. This is the **time of check to time of use** issue, often abbreviated as TOCTOU.

For example: permission depends on the invoice's project. After permissions are checked, another request moves the invoice to a project the caller cannot access. If the initial operation proceeds on the new version, the scope has shifted.

Depending on architecture, the system can use transactions, appropriate locks, version-conditional updates, or re-evaluation before critical effects. A transaction on the invoice database does not automatically lock permission state residing in a separate IAM service. When permissions and data live in different systems, freshness requirements and concurrent change handling must be clearly defined.

## 7. Operations often under-modeled

### 7.1. List, search, and count

Permission to read one invoice does not implicitly permit listing all invoices. Conversely, permission to open a list screen does not mean every record may appear.

For lists, determine:

1. Is the caller permitted to run a query within this scope?
2. Which records are allowed to appear in the results?
3. Which fields of each record are allowed to be displayed?
4. Do totals, suggested filters, and pagination metadata disclose out-of-scope data?

If the database counts 200 invoices while the user may view only 12, returning `total = 200` can disclose out-of-scope data volume. When policy requires hiding that information, counts must apply the same permission scope.

Filtering after pagination can also produce empty pages, wrong page counts, or omitted valid records. Querying and pagination must be designed alongside permission scoping rather than filtering only in the UI after sending data to the browser.

### 7.2. Create

Since the new resource does not yet exist, checks usually target the containing tenant, project, folder, or collection. The backend simultaneously validates attributes required during creation.

For example, permission to create invoices in `project-p7` does not permit sending `projectId = project-p9` in the body to create an invoice elsewhere. References such as customers, projects, or payment accounts must also belong to valid scopes.

If setting `ownerId` to someone else is allowed, define who may assign ownership. If not allowed, the backend sets it automatically per system rules.

### 7.3. Update and per-field control

Permission to edit an object may apply only to certain fields. For instance, an employee may change their display name but must not edit their own `isAdmin` flag or role list.

Do not map an entire payload directly onto a data entity and save it without field restrictions. That easily enables unauthorized modifications through bulk field binding, commonly called **mass assignment**.

For invoices, editing a description may fall under `invoice:edit-draft`, whereas changing a payee requires distinct behavior and controls. When a request contains multiple change groups, the system must verify sufficient permissions for the actual changes or reject the request per the defined contract.

### 7.4. Moving resources and changing links

Moving a resource from project A to project B impacts multiple scopes. A user permitted to edit resources in A is not necessarily permitted to introduce data into B or alter permissions of users in B.

Permissions on the source resource, permission to place resources into the target, tenant constraints, and effects on role bindings must be defined. For tenant transfers, controls can be even stricter than moves between two projects within the same tenant.

Similarly, attaching a file to an invoice requires verifying the file is permitted for use and belongs to an appropriate scope. Permission to edit an invoice does not automatically grant access to any arbitrary submitted `fileId`.

### 7.5. Batch and bulk operations

Suppose a request asks to delete 20 resources, of which the caller is permitted to delete only 19. Two common contracts exist:

| Contract | Behavior to state explicitly |
| --- | --- |
| All or nothing | Execute only when every item is permitted and eligible; requires corresponding atomicity mechanisms |
| Partial success allowed | Check each item, return per-item results per contract, and record what was executed |

Do not check permissions on the first item and apply the result to the entire list. Permission to invoke a bulk endpoint also does not prove permission on every item.

Even when an API allows partial success, error details for an item must still follow resource existence disclosure policies.

### 7.6. Exports, file downloads, and signed URLs

Permission to view individual records and permission to bulk-export data can differ. Someone allowed to view invoices in daily work is not necessarily allowed to download full historical datasets.

If an export operation generates a file, that file becomes a new resource needing protection:

- Who may trigger the export and which data is included?
- Who may view the export job status?
- Who may download the result and for how long?
- When the requester's permissions are revoked, under what conditions may the result still be downloaded?

A signed URL typically grants access according to conditions bound to the signature. In common models, anyone holding a valid URL can use it. Therefore, check permissions before issuing it, and limit resource, behavior, and lifetime per service capabilities. Having a secure URL-issuing endpoint is insufficient if the backing storage still allows public downloads.

### 7.7. Background jobs and workload identities

A request valid when enqueued may be processed after the user has lost permissions. The system must specify which model the job runs under:

- **Running on behalf of a user**: store controlled delegation context and specify when permissions must be re-evaluated.
- **Running as a service duty**: the workload uses its own identity with permissions scoped to that responsibility.

Do not merely store `requestedBy` and let a worker execute everything with broad privileges without scope constraints. Queue data still must be verified: action type, target resource, and submission source all affect execution decisions.

When to re-evaluate permissions depends on business logic. For critical workflows, clearly define whether permissions must be valid at request time, execution time, or both; "already in the queue" does not answer that question automatically.

## 8. Permission boundaries to distinguish

| Boundary | Control question | Error example |
| --- | --- | --- |
| Function | Is the subject allowed to perform this action? | Regular user calls admin role assignment API |
| Object | Is the subject allowed to perform the action on this specific resource? | Changing ID to read another organization's invoice |
| Attribute | Which fields may the subject read or modify? | Modifying own `isAdmin` field in profile |
| Scope | Is the resource within the granted tenant, project, or relationship? | Using project A's permissions to export project B's data |
| Access path | Do all entry points enforce the same protection boundary? | API blocks file download yet storage URL is public |

Missing object-level permission checks is commonly called **Broken Object Level Authorization (BOLA)**. In scenarios using direct references such as IDs to access out-of-bounds objects, the term **Insecure Direct Object Reference (IDOR)** also frequently appears.

Allowing out-of-bounds function calls belongs to **Broken Function Level Authorization (BFLA)**. Each category highlights a different boundary; checking only one boundary does not solve the others.

### 8.1. Missing information is not permission

If a policy cannot be found, required attributes cannot be retrieved, or the policy decision service fails, the system has no basis to allow the protected operation.

Safe behavior is stopping the protected effect and handling the error per operational contracts. This does not mean returning the exact same message for an infrastructure error and a permission denial; it means neither may silently bypass access control.

### 8.2. Caches must reflect the true decision

If caching decisions, the cache key must distinguish all factors that alter that decision. Caching solely by `userId` or `userId + action` can accidentally apply permissions from resource A to resource B.

Depending on the model, decisions also depend on tenant, resource, permission version, resource attributes, session state, or context conditions. Appropriate expiration or invalidation mechanisms are needed when those factors change.

There is no single cache key or TTL suitable for every system. The core requirement is not reusing results outside the scope and freshness guaranteed by the original decision.

## 9. IAM objects are also resources to protect

IAM does not only protect business data. Permission management objects themselves are high-impact resources:

| IAM resource | Illustrative protected operation | Impact |
| --- | --- | --- |
| Account | `account:disable` | Prevents an identity from continuing to operate per system mechanism |
| Session | `session:revoke` | Terminates a specific session |
| Role binding | `role-binding:create` | Grants permissions within a scope |
| Policy | `policy:update` | Changes how permissions are evaluated |
| Workload credential | `credential:rotate` | Replaces service credentials |

Permission to edit an account name should not accidentally imply permission to assign roles. Permission to manage a group also needs clear definition on whether adding members to privileged groups is allowed.

In particular, grant operations must control **whether this permission type may be granted, to this target, within this scope**. Checking only "allowed to edit role bindings" can let someone grant themselves permissions exceeding their assigned authority.

This is why actions like role assignment, policy updates, and credential creation typically require explicit modeling, with corresponding scopes and audit trails.

## 10. Recording resources and operations for auditing

Logs must help answer: who requested which operation, on which resource, with what outcome, and why the system reached that decision.

An illustrative event:

```json
{
  "eventType": "access_decision",
  "subjectId": "user-18",
  "action": "invoice:approve",
  "resourceType": "invoice",
  "resourceId": "INV-204",
  "tenantId": "tenant-a",
  "decision": "DENY",
  "reasonCode": "OUTSIDE_APPROVAL_SCOPE",
  "correlationId": "req-example-7"
}
```

Detailed reason codes for internal operations do not necessarily get returned verbatim to clients. Logs are also data requiring protection: do not write access tokens, secrets, entire invoices, or unnecessary sensitive fields.

Distinguish the **allow decision** from the **execution result**. A request may be allowed yet fail due to state conflict or storage error. An "ALLOW" log does not prove the invoice was successfully approved. For worker-based chains, correlation IDs link the initial request, permission decision, and execution outcome.

## 11. How to build a resource–operation model

When designing a new feature, follow this sequence:

1. **List effects requiring protection.** Consider data read out, state mutated, resources consumed, and permissions that might be granted.
2. **Identify resources and scopes.** Specify resource type, identifier, tenant, parent resources, and relevant references.
3. **Name actions by business semantics.** Separate behaviors needing independent authorization, such as read, export, approve, and pay.
4. **Identify attributes and authoritative sources.** Know which attributes come from IAM, the resource store, or verified context.
5. **Define relationships among permissions.** If parent permissions imply child permissions or one action implies another, document it explicitly.
6. **Identify enforcement points.** Cover APIs, internal services, background processing, and direct paths to data or files.
7. **Specify behavior when permissions are indeterminate, data mutates, or requests contain multiple items.** Avoid leaving such details to accidental code behavior.
8. **Design audit trails.** Capture sufficient subject, action, resource, scope, and outcome to explain an event.

The output can be a simple contract table like:

| Descriptor field | Example |
| --- | --- |
| Action | `invoice:approve` |
| Resource type | `invoice` |
| Logical identifier | Tenant and invoice ID |
| Required attributes | Tenant, project, creator, state |
| Attribute source | Server-managed invoice data |
| Permission conditions | Approval permission in assigned scope; no self-approval |
| Business conditions | Invoice is pending approval |
| Enforcement point | Service executing state transition, shared across entry points |
| Outcome to record | Access decision and state transition result |

## 12. Self-check understanding

### Scenario 1: Hard-to-guess URLs

An API uses UUIDs for all documents and only verifies a valid access token. Is the design sufficient?

**Analysis:** Insufficient. A UUID is an identifier, not authorization evidence. The API still must check the action on the specific document and the caller's scope.

### Scenario 2: Creation permission when the resource does not yet exist

A person may create invoices in project A but sends a body containing project B. Where should the check occur?

**Analysis:** Check against the identified and verified target creation scope; validate body fields against that scope. Do not create first and then check permissions on the newly generated invoice.

### Scenario 3: Allowed to read so allowed to export

An employee may view invoices for their job. Should downloading the entire invoice history be automatically allowed?

**Analysis:** Requires a separate policy decision. Exporting has a different scope and impact than reading a single object. If allowed, the export still must contain only data within valid scope, and the output must have download controls.

### Scenario 4: Admin endpoint already checks role

A role-assignment endpoint requires the project admin role. The caller passes the ID of a system-wide admin role. Is the current check sufficient?

**Analysis:** Insufficient if checking only the caller's role name. Must control which role types may be granted, who may receive them, and the grant scope; while preventing exceeding assigned authority.

### Scenario 5: Slow worker

A person has permission to request a data export, then loses permission before the worker starts processing. Should the worker proceed?

**Analysis:** The answer depends on the defined delegation contract. The system must specify when permissions must remain valid, who the executing subject is, and when to re-evaluate. Enqueuing must not be implicitly treated as an indefinite permit.

## Conclusion

An IAM decision is meaningful when it binds **subject, operation, resource, and context** together. The resource identifies what is being protected; the protected operation identifies the behavior requiring permission before producing an effect.

When identifiers, tenants, container scopes, attributes, and business actions are modeled clearly, the system has a solid basis for applying least privilege, separation of duties, and auditing. That boundary must hold end to end from the initial request through APIs, file downloads, and background jobs performing the final operation.
