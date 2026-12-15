# Broken access control: identifying and preventing unauthorized access

## 1. Learning objectives

After this lesson, you can:

- Explain broken access control and distinguish access control from identity authentication.
- Identify access flaws at the object, function, property, tenant, and business workflow levels.
- Analyze IDOR/BOLA scenarios, horizontal and vertical privilege escalation, and out-of-scope resource access.
- Design authorization policies based on deny-by-default, least privilege, and server-side checks.
- Verify access permissions for APIs, user interfaces, background jobs, files, and integrated services.
- Monitor, investigate, and remediate unauthorized access incidents with clear evidence.

## 2. What is broken access control?

**Broken access control** occurs when an application fails to properly enforce the rules determining who is allowed to perform which actions on which resources in a specific context. Users may view others' data, modify resources outside their ownership, invoke administrative functions, access another tenant, or bypass a business check step.

Access control is a core part of the attack surface. Every API, administrative page, data export feature, file download endpoint, background job, and state-changing operation is a place where permissions must be defined. If a path can be invoked directly without server-side permission checks, hiding buttons in the UI does not protect the resource.

A proper authorization decision must consider at least:

- **Subject:** the requesting user, service account, workload identity, or process.
- **Action:** read, create, update, delete, approve, export, share, or administer.
- **Resource:** record, file, report, tenant, API, function, or configuration.
- **Context:** tenant, business state, device, time, request origin, and other conditions.
- **Policy:** the rules determining whether the request is allowed or denied.

A valid login session only proves that an identity has been authenticated. It does not automatically grant access to every resource or function.

### 2.1. Distinguishing authentication and authorization

| Concept | Question | Example |
|---|---|---|
| Authentication | Who is this person or workload? | Verifying a password, passkey, certificate, or token |
| Authorization | What is this identity allowed to do on which resource? | A user may only view records belonging to their assigned tenant and scope |
| Accounting / audit | Who performed which action and when? | Recording who modified a record, timestamp, and outcome |

Authentication flaws and authorization flaws can appear together, but they are verified differently. An application may authenticate very well, requiring MFA for every user, yet still allow any logged-in user to read records by changing an ID in the URL. This is an authorization flaw.

### 2.2. Horizontal and vertical privileges

- **Horizontal privilege escalation:** a user accesses resources belonging to another user with the same privilege level, such as viewing orders or profiles that do not belong to them.
- **Vertical privilege escalation:** a lower-privileged user performs functions intended for a higher role, such as calling an administrative API or changing security configurations.
- **Cross-tenant access:** a user or workload accesses data, resources, or operations belonging to another tenant.
- **Unauthorized property access:** a user reads or modifies data fields outside their permission scope, even when allowed to access the overall record.

These forms are often grouped together as access control flaws. A single request may cross multiple boundaries at once, such as a regular user modifying the **role** field of an account belonging to another tenant.

## 3. Common forms of broken access control

### 3.1. Unauthorized direct object access

IDOR (Insecure Direct Object Reference) and BOLA (Broken Object Level Authorization) occur when an application relies on an object identifier without verifying that the caller has permission on that object.

For example, an API accepts a request to view an invoice by invoice ID. A logged-in user can change the invoice ID in the request and receive someone else's data if the server only checks the login session. Sequential identifiers, hard-to-guess UUIDs, or obfuscated paths do not replace permission checks.

Permissions must be verified across every read, update, delete, download, share, and export operation on an object. Checking permissions when opening a page while skipping them on the update API still creates a vulnerability.

### 3.2. Accessing functions without the right role

Broken Function Level Authorization occurs when an application fails to check the caller's permissions for a function. A user can call an administrative endpoint directly even if the UI does not display the corresponding button.

Common examples:

- Regular users calling account management or configuration endpoints.
- Support staff accessing approval functions reserved for managers.
- Read-only accounts successfully calling delete or state-changing APIs.
- Internal APIs exposed to external clients without role checks.

Controls must be applied at each action and endpoint. Checking a broad role at the start of a session is insufficient if functions have different permission scopes.

### 3.3. Accessing or modifying unauthorized properties

Broken Object Property Level Authorization occurs when a user has access to an object but is allowed to read or modify fields beyond their scope. Examples:

- An API returning internal fields such as administrative notes, identifying information, or unnecessary sensitive data.
- An update API accepting fields such as **isAdmin**, **ownerId**, **tenantId**, **approvalStatus**, or **creditLimit** from the user payload.
- A profile editing feature allowing changes to fields reserved for administrators.

This is a common risk in APIs that accept broad JSON payloads or automatically bind payloads to models. It is necessary to explicitly define which fields are readable and which fields are writable for each role, action, and state.

### 3.4. Bypassing business workflow order

Some permissions are only valid when a workflow reaches a specific state. If an application checks role-based permissions without checking business state, users can:

- Submit an order directly into the paid state.
- Approve a request they were not assigned to.
- Complete a workflow before a mandatory check or confirmation step.
- Modify a record after it has been locked or closed.
- Re-invoke an already completed operation to cause duplicate effects.

Authorization must therefore consider both the subject's permissions and state conditions. Having a manager role does not necessarily mean being allowed to approve every request at every step.

### 3.5. Bypassing controls on secondary channels

Flaws may appear only in a less-tested access path:

- Legacy API versions or endpoints no longer used by the UI.
- GraphQL resolvers, WebSocket messages, or RPC methods.
- Background jobs, queues, and workers processing requests on behalf of users.
- Export, download, preview, or share-link generation features.
- Support interfaces, internal tools, and vendor-facing APIs.
- Static files, object storage, or CDNs with inappropriate access permissions.

The function inventory must include paths that do not appear in UI navigation.

## 4. Boundaries and conditions to verify

### 4.1. User and tenant boundaries

In a multi-tenant system, every operation must determine the authoritative tenant. Do not trust a **tenantId** sent by the client if the server has not verified that the user belongs to that tenant and is allowed to perform the action.

Questions to verify:

- Is the tenant derived from the authenticated identity or from client data?
- Can a user switch tenants in the URL, header, query, or payload?
- Is object ownership verified within the same tenant?
- Are there cross-tenant support or administrative functions, and by what mechanism is that permission granted?
- Are caches, exports, searches, and reports keyed separately by tenant?
- Do background jobs preserve the correct tenant context from request creation to execution?

### 4.2. Role and permission boundaries

RBAC (Role-Based Access Control) assigns permissions through roles. ABAC (Attribute-Based Access Control) evaluates attributes of the subject, resource, and context. Real-world systems may combine both models.

| Model | Core components | Suitable when |
|---|---|---|
| RBAC | User/group → role → permission | Roles are relatively stable and functions are clear |
| ABAC | Subject, resource, action, and context attributes | Permissions depend on tenant, ownership, state, or conditions |
| Relationship-based | Relationships between subjects and resources | Sharing, groups, organizations, and complex collaboration relationships |

Regardless of the model used, effective permissions must be controlled. A person can receive permissions through multiple groups or relationships; inspecting only direct roles may miss inherited permissions.

### 4.3. Service and machine identity boundaries

Not every request comes from a human user. Microservices, workers, webhook receivers, and scheduled jobs also need their own identities and permissions.

- Use a separate service identity for each service or function.
- Restrict which APIs a service can call and which resources it may access.
- Propagate user context in an authenticated manner when a service acts on behalf of a user.
- Distinguish service permissions from end-user permissions.
- Do not treat a request coming from the internal network as inherently trustworthy.
- Review permissions of workers, job schedulers, webhooks, and integration accounts.

A service with broad data read permissions should not automatically use those permissions for every user request. If an action is performed on behalf of a user, the appropriate authorization context must be preserved and checked.

### 4.4. File and generated data boundaries

Files, reports, copies, and share links often have access paths different from the main API. Verify:

- Preview, download, export, and share permissions.
- How file ownership and tenant are determined.
- Signed links having expiration, scope, and revocation capability.
- Bucket/object policies and inherited permissions.
- Temporary files, exports, and caches after permissions are revoked.
- Access permissions via CDNs, email, or third-party storage systems.

If a download link can be used long-term or is not bound to a recipient, removing permissions in the application may fail to revoke access at the storage layer.

## 5. Secure authorization design

### 5.1. Deny by default and least privilege

Every request should be denied until an explicit rule allows it. When adding a new endpoint or action, the default state must be no access. Do not use logic like "allow unless forbidden."

Grant least privilege by:

- Specific resource or required set of resources.
- Specific action such as read, update, approve, or delete.
- Tenant scope and ownership.
- Business state.
- Time or context when needed.
- Actor's role and responsibilities.

Avoid using broad roles like admin for routine tasks. If emergency access exists, restrict who can be granted it, duration, approval, and auditing.

### 5.2. Server-side permission checks for every request

The server must verify permissions every time a sensitive operation is performed. The UI only serves user experience; it is not a security boundary.

Pseudocode example for viewing a record:

~~~python
def get_invoice(current_user, invoice_id):
    invoice = invoice_repository.find(invoice_id)

    if invoice is None:
        raise NotFound()

    if not authorization.can(
        subject=current_user,
        action="invoice:read",
        resource=invoice,
        context={"tenant_id": current_user.tenant_id},
    ):
        raise NotFound()

    return invoice_view_for(current_user, invoice)
~~~

In this example, permissions are checked on the object loaded from the data store. Returning `NotFound` instead of `Forbidden` can help avoid disclosing the existence of an object, depending on product policy. Ensure every other access path to invoices uses the same rule.

### 5.3. Checking permissions before modifying data

Update operations must verify the object, action, allowed fields, and business state. Do not map the entire client payload directly onto a data object.

~~~python
def update_profile(current_user, profile_id, request_data):
    profile = profile_repository.find(profile_id)

    if profile is None:
        raise NotFound()

    if not authorization.can(
        subject=current_user,
        action="profile:update",
        resource=profile,
    ):
        raise NotFound()

    allowed_fields = {"display_name", "phone_number"}
    changes = validate_fields(request_data, allowed_fields)

    profile.apply(changes)
    profile_repository.save(profile)
    return profile_view_for(current_user, profile)
~~~

This example only allows updating two defined fields. Fields such as `role`, `owner_id`, `tenant_id`, and `approval_status` require separate workflows with appropriate permissions and auditing. In a real implementation, concurrency handling, data version checks, and permission verification at write time are required.

### 5.4. Scoping queries by permissions

The data set can be constrained directly in the query to reduce the risk of forgetting object checks after loading. For example, a query only searches for invoices within the allowed tenant and ownership scope.

~~~sql
SELECT invoice_id, amount, status, created_at
FROM invoices
WHERE invoice_id = :invoice_id
  AND tenant_id = :authorized_tenant_id
  AND owner_id = :authorized_owner_id;
~~~

The values `authorized_tenant_id` and `authorized_owner_id` must be derived from server-verified context. Do not take them directly from client parameters and treat them as trustworthy. For shared permissions or support roles, queries must accurately reflect the corresponding policy.

### 5.5. Controlling data fields and API responses

- Use explicit input schemas and an allowlist of writable fields.
- Use separate response models for each role and purpose.
- Strip internal fields, secrets, unnecessary personal data, and administrative metadata.
- Check permissions per property when sensitive fields exist.
- Avoid mass assignment and automatic binding to full entities.
- Apply similar controls to GraphQL selections, nested objects, and resolvers.
- Do not rely on clients omitting fields or hiding features.

### 5.6. Preserving authorization context in background jobs

When a request creates a job or event, determine on whose behalf the job runs and what it is permitted to do.

- Record the verified requester, tenant, resource scope, action, and correlation ID.
- Distinguish jobs executing on behalf of a user from system jobs.
- Re-check permissions when the job runs if permissions could change while queued.
- Restrict the worker's service identity to the specific job type.
- Do not accept a tenant or owner from a message without verifying source and integrity.
- Check permissions when workers read files, send notifications, export, or change state.

## 6. Lifecycle and business-state controls

Authorization is not a static decision made at login time. Permissions can change when users switch groups, resources change owners, tenants are locked, or workflows reach new states.

### 6.1. Ownership and sharing

Clearly define:

- Who is the resource owner?
- By what relationship are others allowed access: shared, group member, assignee, or administrator?
- Can sharing rights be forwarded to others?
- Can the owner revoke sharing?
- When a user leaves a group or tenant, how are old permissions revoked?
- Do files and copies generated from a resource inherit permissions?

Ownership should not be inferred solely from a user ID sent in the request. Ownership relationships must be verified from authoritative server-side data.

### 6.2. State and approval workflows

A workflow may have states such as Draft, Submitted, Approved, Rejected, and Closed. Permission to change state must be tied to the assignee, role, and current state.

Example:

| Current state | Action | Condition |
|---|---|---|
| Draft | Submit | Draft owner |
| Submitted | Approve | Assigned approver and not the creator if separation-of-duties rules apply |
| Submitted | Reject | Assigned approver |
| Approved | Edit | Only roles permitted to reopen per workflow |
| Closed | Reopen | Special permission and audited reason |

State checks must occur server-side within the same transaction or atomic operation as the update. Checking first and writing later allows state to change between the two steps and creates a race condition.

### 6.3. Permission revocation and caching

- Revoke sessions, tokens, and permissions when roles or sharing relationships change.
- Define a maximum validity duration for permission caches.
- Avoid caching authorization decisions without binding tenant, principal, resource, and policy version.
- Delete or invalidate download links when permissions are revoked.
- Check caches at the API gateway, CDN, browser, and service-to-service layers.
- Ensure new permissions are not applied before policies and related data synchronize.

Caching can keep revoked permissions valid for a period of time. For sensitive operations, a clear invalidation strategy and a time-to-live suited to the risk level are required.

## 7. Testing broken access control

Testing must verify both allowed and denied cases. A test suite that only proves legitimate users can access resources will miss authorization flaws.

### 7.1. Subject – action – resource test matrix

Build a matrix across multiple identities and resource types:

| Subject | Own resources | Same-tenant resources | Other-tenant resources | Admin functions |
|---|---|---|---|---|
| Regular user | Per permissions | Per sharing/assignment | Deny | Deny |
| Group manager | Within managed scope | Assigned groups | Deny | Only granted functions |
| Tenant admin | Per tenant policy | Per tenant policy | Deny by default | Within managed tenant |
| System admin | Per special privilege | Per special privilege | Per approval and scope | Per admin policy |

The actual matrix must be tailored to business rules. Avoid assuming that tenant admins can view every tenant's data or that system admins are always permitted to bypass every control.

### 7.2. Test categories to execute

- **Object-level:** swap IDs, owners, tenants, or parent IDs; test read, modify, delete, and download.
- **Function-level:** invoke higher-role endpoints directly; test different HTTP methods and API versions.
- **Property-level:** add non-allowlisted fields, modify role, owner, state, amount, or sensitive attributes.
- **Workflow-level:** call actions out of order, repeat actions, skip approval steps, or modify after closure.
- **Tenant-level:** alter tenant context in URLs, headers, tokens, payloads, cache keys, and job messages.
- **File-level:** test share links, object keys, signed URLs, previews, and exports after permission revocation.
- **Async-level:** verify workers and schedulers preserve accurate identity, tenant, scope, and permission state.
- **API-level:** test REST, GraphQL, WebSocket, RPC, and legacy endpoints.

### 7.3. Negative testing and regression testing

For each authorization rule, create at least one allowed case and disallowed cases. When a flaw is discovered, keep regression tests to ensure the fix is not lost in future changes.

Example test table:

| Case | Expected result |
|---|---|
| User A reads A's invoice | Allow if permissions and state are valid |
| User A changes ID to B's invoice | Deny |
| Regular user calls account deletion API | Deny |
| User modifies `role` field in payload | Deny or ignore per explicit policy |
| Tenant A user accesses Tenant B resource | Deny |
| Approver self-approves own request when rule forbids it | Deny |
| Worker processes job after requester's permissions are revoked | Handle per defined policy, re-checking when needed |

### 7.4. Automated testing and design review

- Add authorization tests to unit tests, integration tests, and API contract tests.
- Use fixtures with multiple tenants, owners, roles, and business states.
- Review routes, controllers, resolvers, services, and repositories to find policy bypass paths.
- Use static analysis or lint rules to detect endpoints missing permission checks according to project patterns.
- Inspect logs during denied tests to confirm the system records them properly without leaking data.
- Run tests in approved environments using test data, avoiding unauthorized access to real data.

## 8. Monitoring and detecting unauthorized access

Authorization logs must contain enough information to reconstruct decisions without recording secrets or unnecessary sensitive data.

Useful fields include:

- Principal ID or workload identity.
- Tenant and permission groups at request time.
- Action, resource type, and resource reference ID.
- Allow or deny outcome and relevant policy/rule.
- Request source, device, API route, and correlation ID.
- Timestamp, policy version, and business state.
- Standardized error code or denial reason.

Signals to monitor:

- An identity repeatedly requesting resources outside its ownership scope.
- Users calling administrative endpoints not normally used by their role.
- Multiple attempts across different IDs or tenants within a short time.
- A principal unexpectedly modifying permission, owner, or state fields.
- Spikes in downloads or exports.
- Jobs running under an identity mismatched with the requester or tenant.
- Revoked permissions still resulting in successful requests from cache or old links.
- A policy change expanding permissions across many groups or resources at once.

Alerts should combine resource sensitivity, frequency, scope, and context. A single 403 error may be a user mistake; a sequence probing multiple tenants and bulk data exports requires priority investigation.

## 9. Incident response and remediation

When unauthorized access is detected:

1. Identify the affected principal, resources, tenants, actions, and time window.
2. Revoke sessions, tokens, share links, or permissions that may be abused.
3. Disable or restrict the faulty endpoint, feature, or job per incident response procedures.
4. Preserve audit logs, request metadata, policy versions, and evidence at storage/API gateways.
5. Determine what data was viewed, modified, downloaded, shared, or deleted.
6. Check other resources and tenants sharing the same flaw or policy.
7. Fix the rule at the authorization enforcement point, add regression tests, and verify effective permissions.
8. Restore service after verifying both allowed and denied cases.
9. Notify data owners and stakeholders according to organizational incident procedures.
10. Update the endpoint inventory, threat model, and review process.

Do not merely patch one URL or hide a UI button. Find the root cause in policies, inherited permissions, data queries, caches, workers, or secondary API paths.

## 10. Real-world example: multi-tenant order management API

A commerce platform serves multiple stores. An API accepts an order ID and returns detailed information. Logged-in users can access orders belonging to other stores by changing the order ID in the request. The API validates the token as valid but fails to verify the order's tenant and ownership relationship.

Analysis shows:

- Authentication works properly: the token belongs to a valid user.
- Authorization lacks object-level checks: the API does not verify that the order belongs to a store the user is permitted to access.
- Export APIs and update endpoints share the same query pattern and carry similar risk.
- Response caching uses only the order ID as the cache key, omitting tenant and principal.

Revised design:

1. Derive the tenant from the authenticated identity and verify membership server-side.
2. Query orders within the permitted tenant and ownership scope.
3. Apply policies to reading, updating, canceling, exporting, and downloading invoices.
4. Use response schemas returning only fields the user is allowed to view.
5. Separate cache keys by tenant and permission scope; invalidate cache when permissions or ownership change.
6. Add tests with users from two stores, including ID-swapping and secondary endpoint calls.
7. Log audit records for denied requests and alert when a principal probes multiple out-of-scope resources.

After the fix, testing confirms users can access orders within their scope, are denied when requesting orders from another store, and cannot modify administrative fields in payloads. Export and download endpoints must also follow the same rules.

## 11. Broken access control review checklist

- [ ] Every endpoint, function, and task has explicit authorization rules.
- [ ] Authentication and authorization are evaluated as two separate decisions.
- [ ] Permissions are checked server-side for every sensitive request.
- [ ] Every object operation verifies owner, tenant, or sharing relationship.
- [ ] Administrative functions and privileged operations have dedicated permission checks.
- [ ] Payloads and responses use field allowlists by role and action.
- [ ] Tenant context is derived or verified from a trusted identity.
- [ ] Workers, webhooks, and service-to-service calls preserve accurate principal, tenant, and scope.
- [ ] Business workflows check state and assignees.
- [ ] Caches, signed URLs, CDNs, and share links have expiration and revocation mechanisms.
- [ ] Inherited permissions, groups, roles, and policies are accounted for in effective permissions.
- [ ] Negative tests exist for object, function, property, tenant, file, and workflow levels.
- [ ] Authorization decision logs capture sufficient context without exposing sensitive data.
- [ ] Alerts exist for anomalous access along with incident response procedures.
- [ ] Regression tests are maintained after fixing flaws.

## 12. Self-check exercises

**Exercise 1 — IDOR in an API**

An API returns profiles by `profileId`. User A can log in and view their own profile. Describe the checks needed to verify the API does not allow A to read or modify B's profile.

**Hint:** Check server-side per-object permissions, ownership or sharing relationships, all HTTP methods, export endpoints, and file downloads. Hard-to-guess IDs do not replace authorization.

**Exercise 2 — Property-level permissions**

An account update endpoint accepts `displayName`, `email`, `role`, `tenantId`, and `isActive`. Classify which fields regular users may modify and propose how to protect the remaining fields.

**Hint:** Define an input allowlist, separate administrative functions, check field-level permissions, log audit events, and verify the tenant server-side.

**Exercise 3 — Approval workflow**

An employee creates a refund request and the system allows users with a manager role to approve it. Identify the authorization conditions that must be checked to prevent creators from self-approving, out-of-scope managers from approving requests, or closed requests from being altered.

**Hint:** Check assignee, relationship to creator, tenant, current state, action permission, and atomic updates.

## 13. Conclusion

Broken access control occurs when a system fails to properly restrict subject, action, resource, and context. To reduce risk, enforce server-side permission checks for every operation, verify object and property permissions, protect tenant boundaries, preserve context in background jobs, and check business state. Permission matrices, negative testing, auditing, and monitoring help detect unauthorized access paths before they lead to data exposure or unauthorized changes.
