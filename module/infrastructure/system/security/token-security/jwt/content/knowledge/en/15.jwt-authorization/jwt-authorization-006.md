# Verifying Object Ownership and Preventing Cross-User Access

## 1. Valid Sign-In Does Not Mean Reading Someone Else's Data

A system using JSON Web Tokens (JWT) can successfully verify an access token and identify the caller as a valid user. However, that still does not prove the user is authorized to access every profile, order, invoice, document, or file in the system.

For example, a personal profile application has two users:

~~~text
User A: user-100
User B: user-200

Profile P-A: owner = user-100
Profile P-B: owner = user-200
~~~

User A sends a request:

~~~http
GET /profiles/P-A HTTP/1.1
Authorization: Bearer <token-of-user-A>
~~~

The API verifies the JWT, reads sub = user-100, loads profile P-A, and checks the owner. The request may be allowed.

However, if User A changes the ID to P-B:

~~~http
GET /profiles/P-B HTTP/1.1
Authorization: Bearer <token-of-user-A>
~~~

the API must deny access unless User A has a valid share relationship, manager role, or special privilege for profile P-B. That the token remains valid does not change who owns the profile.

This is the problem of **ownership authorization** and **preventing cross-user access**. Every request must verify the relationship between the authenticated principal and the actual resource.

> **A JWT tells you which principal the token represents; the resource data and application policy determine which objects that principal may access.**

This lesson falls under general Security for JSON Web Tokens (JWT), applying to APIs and applications in general. The principles are independent of any specific programming language or framework.

## 2. Owner, Principal, and Actor

In an authorization decision, distinguish three roles:

- **Principal:** the subject identified from the verified JWT, such as a user or service account.
- **Owner:** the owner or entity accountable for the resource under the business model.
- **Actor:** the entity executing the current action. The actor may be the same as the principal or a service/delegate acting on the principal's behalf.

Example:

~~~text
Principal: user-100
Actor: user-100
Resource: document-501
Owner: user-100
Action: document.read
~~~

When User A reads their own document, principal and owner match.

In another case:

~~~text
Principal: user-100
Actor: support-agent-9
Resource: document-501
Owner: user-100
Action: document.read
~~~

A support agent is operating on behalf of user-100. This is not the support agent's own ownership; it is a delegation relationship that must be verified separately.

Do not reduce all cases to a single ID equality check. The system must identify **who the principal is, who is acting, who owns the resource, and which relationship permits the action**.

### 2.1. Identifying the Principal from a JWT

A JWT access token may contain:

~~~json
{
  "iss": "https://identity.example.test",
  "sub": "user-100",
  "aud": "https://api.example.test/profiles",
  "exp": 1900003600,
  "scope": "profile:read profile:update"
}
~~~

This is an illustrative decoded payload, not a complete token with a real signature. Claims iss, sub, aud, and exp carry JWT meanings; scope depends on the issuance profile/contract.

When mapping the subject to an internal account, use the **(iss, sub)** pair because subject is typically unique only within an issuer's namespace. Never assume sub is always the database user ID.

### 2.2. Owner ID Must Come from Authoritative Resource Data

Suppose a client sends:

~~~json
{
  "profile_id": "P-200",
  "owner_id": "user-100"
}
~~~

The API must never trust the client-supplied owner_id to conclude P-200 belongs to user-100. The server must load the profile from an authoritative data source and read the real owner from the record.

Similarly, the following attributes must be controlled:

- **owner_id:** current owner.
- **created_by:** record creator.
- **tenant_id:** owning or managing organization.
- **shared_with:** sharing list or relationships.
- **delegated_to:** delegated actor.
- **status:** business state affecting permitted operations.

Clients may supply such values as inputs to specialized workflows, but the API must verify authorization to change them and must never bind them blindly onto resources.

## 3. How Ownership Authorization Differs from Authentication and Scope

| Layer | Meaning | Example |
| --- | --- | --- |
| **Authentication** | Verify token and identify principal. | Valid JWT, principal is user-100. |
| **Endpoint/function authorization** | Check whether principal may invoke the capability. | Token has scope profile:read. |
| **Ownership authorization** | Check relationship between principal and object. | profile.owner_id = user-100. |
| **Relationship/exception policy** | Check supplemental privileges beyond direct ownership. | Document shared with user-100 or user-100 is an authorized guardian. |

Scope profile:read may be necessary to read profiles, yet it does not grant permission to read everyone's profile. Permission to read a resource type and permission to read a specific record are two separate questions.

A simple policy:

~~~text
ALLOW profile.read when:
    JWT is valid for Profile API
    AND token has scope profile:read
    AND principal is identified
    AND (
        profile.owner_id = principal.id
        OR active sharing relationship exists
        OR valid delegation/admin right exists
    )

All other cases: DENY
~~~

If an API only verifies JWT and scope before loading a profile by ID, it is vulnerable to cross-user access.

## 4. IDOR and BOLA in Cross-User Access

**Insecure Direct Object Reference (IDOR)** describes situations where an application uses a client-referenced direct identifier without checking proper authorization on that object.

**Broken Object Level Authorization (BOLA)** is the OWASP API Security Top 10 term for APIs failing to enforce principal permissions on requested objects.

Example:

~~~text
User A has a valid token.
User A has scope order:read.
API receives GET /orders/ORDER-200.
ORDER-200 belongs to User B.
API only checks token and scope and returns the order.
~~~

This is an ownership authorization flaw. Using hard-to-guess UUIDs does not fix the root cause: users can still obtain IDs from emails, browser history, logs, share links, exports, or other endpoints.

### 4.1. Places Where IDs Can Appear

Do not check IDs solely in the URL path. Object IDs may be sent via:

- Path parameters: /orders/{orderId}.
- Query parameters: ?orderId=...
- JSON body: {"order_id":"..."}.
- Custom headers.
- ID lists in bulk requests.
- Parent and child IDs in nested endpoints.
- Cursors, export job IDs, or file IDs.
- GraphQL arguments or nested fields.

Every access path must make an authorization decision on the actual target object.

### 4.2. ID Swapping Is a Basic Security Test

With two users A and B:

~~~text
User A + Resource A -> ALLOW if policy permits
User A + Resource B -> DENY unless supplemental relationship exists
User B + Resource B -> ALLOW if policy permits
User B + Resource A -> DENY unless supplemental relationship exists
~~~

Test with sequential IDs, UUIDs, IDs leaked in valid responses, and IDs passed in body or query.

## 5. Ownership Relationship Models

Not every resource has exactly one owner. Data models must reflect actual business relationships.

### 5.1. Single Owner

For example, personal profiles or private notes:

~~~text
profile_id | owner_id
-----------|---------
P-100      | user-100
P-200      | user-200
~~~

Policy:

~~~text
ALLOW profile.read if profile.owner_id = principal.id
~~~

This model is easy to reason about, yet still requires checking action type and state. An owner might be allowed to read a record while forbidden from deleting one under regulatory retention.

### 5.2. Organization-Owned Resource

An invoice may belong to a company rather than an individual employee:

~~~text
invoice_id | tenant_id | created_by
-----------|-----------|-----------
INV-100    | company-a | user-100
INV-200    | company-a | user-200
INV-300    | company-b | user-100
~~~

That user-100 created INV-300 does not mean they own or may view that invoice. Company-b membership, role permissions, and organization policies govern access.

Distinguish:

- **tenant owner:** the organization owning the data.
- **record creator:** the principal who created the record.
- **business owner:** the person accountable in the business process.
- **current assignee:** the person currently assigned to handle it.

These fields are not synonymous. Do not use created_by in place of owner_id when business workflows permit handoffs or reassignment.

### 5.3. Co-Ownership (Multiple Owners)

A shared workspace, project, or joint account can have multiple owners:

~~~text
resource_id | principal_id | relation
------------|--------------|---------
WS-100      | user-100     | owner
WS-100      | user-200     | owner
WS-100      | user-300     | editor
~~~

Here, ownership is a many-to-many relationship. The API must query the relationship and check whether the relation type suffices for the action. An editor is not automatically allowed to delete the workspace or transfer ownership.

### 5.4. Sharing and Collaboration

A document may belong to user-100 while shared with user-200:

~~~text
document_id | principal_id | permission
------------|--------------|-----------
DOC-100     | user-100     | owner
DOC-100     | user-200     | reader
DOC-100     | user-300     | editor
~~~

User-200 can read via the share relationship without becoming the owner. When sharing is revoked, the API must observe the new state per the system's revocation requirements.

### 5.5. Delegation and Acting On Behalf Of

One person may be delegated to act on behalf of another:

~~~text
delegator = user-100
delegate  = user-200
resource  = account-500
actions   = [account.read, payment.create]
validity  = 2026-11-01 through 2026-11-30
~~~

Delegation must specify scope, actions, time bounds, and explicit conditions. Being delegated does not turn the delegate into an owner. When evaluating a request, know who is represented, who the actor is, and what privileges were delegated.

## 6. Checking Owner and Relationships per Action

Ownership does not necessarily include every action. A policy must define separately:

| Action | Example Conditions |
| --- | --- |
| **Read** | Owner or shared user with read access. |
| **Update** | Owner or editor; allowed fields only. |
| **Delete** | Owner with delete rights and resource not locked/retained. |
| **Transfer ownership** | Current owner or authorized admin; eligible recipient. |
| **Share** | Owner or principal with share permission; cannot grant above own privileges. |
| **Approve** | Designated approver, no separation-of-duties violation, allowed state. |
| **Export** | Read access to dataset and export permission per policy. |

### 6.1. Read Permission

A user may view a document if they are the owner, shared on it, or hold a recognized business relationship. The API must evaluate that relationship at request time with required consistency.

### 6.2. Update Permission

Read permission does not imply update permission. Someone shared as a reader cannot modify content or change owners.

Beyond checking the object, the API must filter updatable fields. For example, a user may change title but not owner_id, tenant_id, classification, or approved.

### 6.3. Delete Permission

Deletion may require extra conditions:

- Current ownership.
- Resource not locked.
- No remaining retention obligation.
- No in-flight dependent transactions.
- Not blocked by policy/legal hold.

Never treat generic update permission as delete permission.

### 6.4. Ownership Transfer

Transferring ownership is sensitive because it changes who controls the resource. The API must:

1. Verify the initiator is the current owner or an actor with appropriate admin privileges.
2. Verify the recipient exists and is eligible to receive ownership.
3. Check whether tenant or organizational boundaries permit the transfer.
4. Determine whether existing shares, delegations, and prior rights are preserved, transferred, or revoked.
5. Execute the update with concurrency control.
6. Audit the old owner, new owner, actor, reason, and timestamp.

Never let clients submit a new owner_id inside an ordinary update request and write it blindly to the record.

## 7. Resource Creation: Assigning Owner from Verified Identity

A common mistake is trusting client-sent owner fields:

~~~json
{
  "title": "Personal Note",
  "owner_id": "user-999"
}
~~~

If the request is sent by user-100 and the API accepts arbitrary owner_id, user-100 can create resources under someone else's name or abuse workflows to manipulate permissions.

For personal resources, a standard safe rule is:

~~~text
owner_id = verifiedPrincipal.id
~~~

The server reads the principal from the verified JWT and assigns ownership per policy. The client may not even need to send owner_id.

If business logic permits creating resources on behalf of another person, require a dedicated action like resource.create_for_user, verify delegation rights, and record both actor and represented subject.

### 7.1. Do Not Confuse created_by and owner_id

~~~text
created_by = user-100
owner_id   = user-200
~~~

This state can be valid when user-100 creates a record on behalf of user-200 under an authorized workflow. Ownership and creator provenance must be stored separately when the business needs both.

## 8. Preventing Mass Assignment and Ownership Attribute Tampering

Suppose an API receives an update request:

~~~json
{
  "display_name": "New Document",
  "owner_id": "user-999",
  "tenant_id": "company-b",
  "shared_with": ["user-999"],
  "access_level": "admin"
}
~~~

If the API binds all fields onto the resource automatically, the client can:

- Transfer ownership to another account.
- Move the resource into another tenant.
- Self-share with another user.
- Escalate its own access level.

This is the **mass assignment / over-posting** vulnerability class. Permission to update an object does not mean permission to update all attributes.

Categorize fields by trust level:

| Field Group | Example | Handling |
| --- | --- | --- |
| Client-editable | title, description | Allow after verifying update permission. |
| Server-managed | owner_id, tenant_id, created_by | Never bind directly from ordinary payloads. |
| Specialized workflows | shared_with, access_level, delegate | Modify only through dedicated policy-enforced actions. |
| Business state | approved, paid, archived | Transition only through valid transitions and authorized actors. |

Request contracts should explicitly specify accepted fields. If a client sends unsupported sensitive fields, the API can reject the request or ignore them per published rule; never silently bind them onto the resource.

## 9. Querying Resources Within User Scope

Checking permissions after loading an object can be correct if done thoroughly, yet querying directly within the principal's scope reduces the chance of accidentally returning unauthorized objects and avoids fetching out-of-scope data.

### 9.1. Dangerous Query Pattern

~~~sql
SELECT *
FROM documents
WHERE document_id = :document_id;
~~~

This query searches solely by ID. If downstream code omits owner or relationship checks, someone else's object can be returned.

### 9.2. Scoping by Owner

~~~sql
SELECT *
FROM documents
WHERE document_id = :document_id
  AND owner_id = :verified_principal_id;
~~~

verified_principal_id must come from the verified principal, never from the request body.

### 9.3. Scoping by Relationship

In sharing models, queries must account for authorized relationships:

~~~sql
SELECT d.*
FROM documents d
WHERE d.document_id = :document_id
  AND (
      d.owner_id = :verified_principal_id
      OR EXISTS (
          SELECT 1
          FROM document_shares s
          WHERE s.document_id = d.document_id
            AND s.principal_id = :verified_principal_id
            AND s.permission IN ('reader', 'editor')
            AND s.revoked_at IS NULL
      )
  );
~~~

This is an illustrative query. Real authorization must distinguish reader/editor and specific actions; a query permitting reads does not automatically permit updates or deletions.

### 9.4. Resource Listings

An endpoint:

~~~http
GET /my/documents?page=1
Authorization: Bearer <access-token>
~~~

must resolve the set of resources the principal is authorized to view before applying pagination:

~~~text
1. Verify principal.
2. Determine resources owned by or validly shared with principal.
3. Apply search filters within that authorized set.
4. Compute totals and paginate over that set.
5. Return metadata reflecting only authorized resources.
~~~

Loading all documents and filtering after pagination can leak totals, ordering, cursors, or produce abnormal empty pages.

## 10. Ownership in Special Scenarios

### 10.1. Family or Group Accounts

A family account may include account holders, members, guardians, and dependent minors. Relationships cannot be reduced to a single owner ID.

Policies must define:

- Who can view whose data.
- Which relationships allow viewing, editing, or managing.
- Whether business rules require age or guardianship verification.
- Time intervals during which relationships are active.
- What happens when a member leaves the group.

### 10.2. Organizational Accounts

An employee may create data inside a tenant without personally owning it. When the employee leaves the organization, the data usually stays with the company; the employee's access must be revoked per current membership and roles.

Do not automatically delete data simply because its creator left the organization. Ownership must reflect business rules, not merely creation history.

### 10.3. Automated Services

A service principal may generate reports or data copies. The resource may belong to the organization or user on whose behalf the job ran. Record separately:

- Executing service/actor.
- Represented subject or tenant.
- Authorization scope.
- Business owner of the resource.

Do not assign ownership to the service merely because the service wrote the record when business rules designate the user or tenant as owner.

### 10.4. Public Resources or Share-by-Link

Some applications allow making documents public or creating share links. Access is then not strictly tied to direct ownership, yet still requires an explicit policy:

- Owners can enable/disable sharing.
- Links specify permitted actions (read/download/edit).
- Links have expiration times and can be revoked.
- Links may require a separate secret/token or additional verification.
- Public links must never bypass tenant, classification, or data policies.

An unguessable URL is not by itself sufficient authorization. If a link acts as a bearer capability, anyone possessing it can use it; consider lifecycle, revocability, and leakage risks.

## 11. Caching and Ownership Data

Caching can leak data across users if authorization context is omitted.

Dangerous cache example:

~~~text
cache key = document_id
value = document response
~~~

User A validly loads DOC-100, and the response is cached by document ID. User B requests the same ID and receives the cached response without running authorization checks.

### 11.1. Cache Keys Must Include Relevant Context

Depending on the model, cache keys may need:

~~~text
issuer
principal
tenant
action
resource_id
authorization_version
representation/field policy
~~~

Not every cache needs all of these fields, yet caches storing data or authorization decisions must partition on every attribute that alters the outcome. A safer pattern in some cases is caching raw internal data and applying policy and field projections per request before responding.

### 11.2. Share Revocation and Ownership Changes

When ownership changes or a share is revoked:

- Invalidate relevant data/decision caches.
- Ensure APIs and deployment regions receive the update within acceptable time bounds.
- Never serve a cached response from a prior principal to a different principal.
- Consider relationship or policy versions to detect stale caches.

For sensitive data, long-lived ALLOW caches create an access window after permissions are revoked.

## 12. Files, Exports, and Background Jobs

Checking ownership on metadata APIs while neglecting indirect access paths still causes cross-user access.

### 12.1. File Downloads

A user may be allowed to read metadata without being allowed to download file contents. The API must check permissions before issuing a download URL and bind the URL to the exact file, action, and expiration.

If a signed URL lasts 24 hours while a share is revoked after 1 minute, anyone holding the URL could still download the file during the remaining window depending on storage behavior. When rapid revocation is needed, consider proxying through the API or checking state at the storage gateway.

### 12.2. Export Jobs

A user requests an export of their documents, and the job runs minutes later:

~~~text
T0: User creates export job while authorized.
T1: Document access permission is revoked.
T2: Background worker begins running.
T3: Export file is generated.
T4: User or someone else downloads the file.
~~~

The system must define when permissions are verified:

- When creating the job.
- When the job executes and reads each resource.
- When the output file is downloaded.

For sensitive data, re-checking permissions at job execution and download prevents stale rights from producing long-lived accessible copies.

### 12.3. Job IDs Are Also Object References

Never let a user download results simply because they know job_id. Verify the job belongs to the principal/tenant or is validly shared, and check permissions on the output data.

## 13. Delegation, Support Access, and Break-Glass

Some workflows require someone else to access resources on an owner's behalf:

- Support staff handling a customer ticket.
- Managers viewing records of direct reports.
- Guardians managing dependent accounts.
- Substitutes covering tasks while an assignee is away.
- Administrators performing emergency break-glass operations.

These are controlled exceptions, never excuses to skip ownership checks.

### 13.1. Delegation Rules

A delegation record should specify:

~~~text
delegator
delegate
resource_scope
allowed_actions
valid_from
valid_until
status
reason
~~~

The API must verify:

1. The delegation was created by an authorized principal.
2. The delegate matches the actor making the request.
3. The resource lies within the delegated scope.
4. The action is in the granted set.
5. The delegation is active and unrevoked.
6. No other limits such as tenant, classification, or resource state are violated.

### 13.2. No Privilege Escalation via Delegation

If an owner only holds read access, the owner cannot grant a delegate delete or admin rights beyond what policy permits. The typical rule is:

~~~text
Delegated permissions
    subset of
Permissions that delegator is allowed to delegate
~~~

Some systems let administrators grant access independently of owners; that is a separate administrative flow requiring explicit auditing and controls.

### 13.3. Support Access and Break-Glass

Support or emergency access should include:

- Reason and linked ticket/case.
- Specific resource scope.
- Short duration.
- Permitted actions.
- Step-up authentication where appropriate.
- Comprehensive auditing and post-incident review.

Never use a global support or admin role to implicitly read all user data in every circumstance.

## 14. Pseudocode: Verifying Document Ownership

The example below illustrates a document-reading API. The JWT verification function must check signature, issuer, audience, timestamps, and access token purpose before trusting claims.

~~~text
function readDocument(request):
    verified = validateAccessToken(
        extractBearerToken(request.headers),
        trustedIssuer = "https://identity.example.test",
        expectedAudience = "https://api.example.test/documents"
    )
    if verified.failed:
        return HTTP 401

    principal = resolvePrincipal(verified.claims.iss, verified.claims.sub)
    if principal is null:
        return HTTP 403

    if not exactScopeContains(verified.claims.scope, "document:read"):
        return HTTP 403

    document = loadDocument(request.path.documentId)
    if document is null:
        return HTTP 404

    relationship = loadRelationship(
        principal,
        document,
        currentTime()
    )

    allowed = (
        document.owner_id == principal.id
        OR relationship.hasPermission("document.read")
        OR validDelegationAllows(principal, document, "document.read")
    )

    if not allowed:
        auditDenied(principal, "document.read", document.id)
        return HTTP 404

    return HTTP 200 with permittedDocumentFields(document, principal)
~~~

This is illustrative pseudocode. In multi-tenant systems, add tenant and membership checks. For sensitive data, relationships and delegations must come from live sources or caches with acceptable staleness bounds.

## 15. Pseudocode: Safe Ownership Transfer

~~~text
function transferOwnership(request):
    verified = validateAccessToken(request.token, expectedAudience = "Resource API")
    if verified.failed:
        return HTTP 401

    actor = resolvePrincipal(verified.claims.iss, verified.claims.sub)
    resource = loadResourceForUpdate(request.resourceId)
    if resource is null:
        return HTTP 404

    if not policy.canTransferOwnership(actor, resource):
        return HTTP 404

    newOwner = resolveEligibleOwner(request.newOwnerId)
    if newOwner is null:
        return HTTP 400

    if not policy.canReceiveOwnership(newOwner, resource):
        return HTTP 400

    oldOwner = resource.owner_id
    updateOwner(resource, newOwner.id)
    revokeOrReevaluateOldOwnerShares(resource, oldOwner)
    recordAudit(
        actor = actor,
        action = "resource.transfer_ownership",
        resource = resource.id,
        oldOwner = oldOwner,
        newOwner = newOwner.id
    )
    return HTTP 200
~~~

In production implementations, checking permissions and updating the owner require transactions or versioning to prevent concurrent duplicate transfers. Policies must also define whether existing shares, delegations, and old rights are kept or revoked after transfer.

## 16. Common Mistakes

| Mistake | Risk | Prevention |
| --- | --- | --- |
| Verifying only JWT and scope | User A can read User B's objects. | Verify ownership/relationships per object. |
| Trusting owner_id from request | Clients claim ownership or transfer objects. | Read owner from a trusted data source. |
| Using created_by instead of owner_id | Records created on someone else's behalf get misauthorized. | Separate creator, owner, tenant owner, and assignee. |
| Treating UUIDs as security | IDs still leak and get replayed. | Enforce authorization even for hard-to-guess IDs. |
| Granting owners every action | Owners delete, transfer, or approve against rules. | Define separate permissions per action. |
| Not checking share/delegation expiration | Users who lost access continue accessing resources. | Check relationship status and validity intervals. |
| Allowing owner updates in generic payloads | Mass assignment transfers resources to others. | Use a dedicated transfer action with policy checks. |
| Keying cache solely by resource ID | User A's response served to User B. | Key caches by authorization context or re-check before returning. |
| Checking permissions after pagination | Totals, cursors, or ordering leak data. | Filter by authorization before count and pagination. |
| Protecting API while forgetting files/jobs | Download links or exports remain accessible after revocation. | Enforce permissions on every access path and output lifecycle. |
| Delegation granting broader rights than delegator | Delegates exceed delegable privileges. | Cap delegated permissions per policy. |
| Not auditing ownership transfers | Hard to investigate unauthorized ownership changes. | Log actor, old/new owner, resource, timestamp, and reason. |

## 17. Testing to Prevent Cross-User Access

Tests should create multiple principals, multiple objects, and multiple relationship types. The goal is proving the API not only works for owners but also properly rejects out-of-scope requests.

### 17.1. Basic Owner Matrix

| Principal | Resource A (owner A) | Resource B (owner B) |
| --- | --- | --- |
| User A | ALLOW per policy | DENY unless other relationship exists |
| User B | DENY unless other relationship exists | ALLOW per policy |
| User C | DENY | DENY |

### 17.2. Sharing Relationship Matrix

| User B's Relationship to Resource A | Read | Update | Delete | Transfer Owner |
| --- | :---: | :---: | :---: | :---: |
| No relationship | DENY | DENY | DENY | DENY |
| Active reader | ALLOW | DENY | DENY | DENY |
| Active editor | ALLOW | ALLOW per field policy | DENY | DENY |
| Revoked share | DENY | DENY | DENY | DENY |
| Read-only delegation | ALLOW | DENY | DENY | DENY |

This is an example matrix; real permissions must follow the business contract.

### 17.3. IDOR/BOLA Tests

- Swap ID in path.
- Swap ID in query.
- Swap ID in body.
- Use ID obtained from another user's response.
- Test both sequential IDs and UUIDs.
- Combine valid parent ID with another object's child ID.
- Submit an object ID list containing both authorized and unauthorized objects.

### 17.4. Ownership Mutation Tests

- Send a different owner_id in create requests.
- Send a new owner_id in ordinary update requests.
- Send a different tenant_id.
- Self-add shared_with or access_level.
- Transfer owner to an ineligible recipient.
- Run two concurrent ownership transfers.
- Verify prior shares and delegations after owner changes.

### 17.5. Cache, File, and Background Job Tests

- User A loads an object, then User B requests the same object via cache.
- Share is revoked while cache has not invalidated yet.
- User's access is revoked before an export job executes.
- Job completes when owner changes; downloader must be re-verified.
- Signed URLs expire or revoke per policy.
- Downloads and previews never exceed permissions on the source document.

### 17.6. Zero Side-Effect Tests

When a request is denied, verify:

- No data is updated or deleted.
- No files or export jobs are created outside scope.
- No notifications are sent leaking someone else's data.
- No owner, share, or delegation is modified.
- No sensitive metadata is returned in errors.

Tests should call actual endpoints rather than only unit-testing an owner-ID comparison helper.

## 18. Ownership Authorization Design Checklist

Before releasing a resource type, define:

1. **Principal:** how is the JWT verified and (iss, sub) mapped?
2. **Owner:** does the resource belong to an individual, tenant, organization, or multiple principals?
3. **Creator and assignee:** do they differ from owner; which fields change upon handoff?
4. **Relationships:** are there shares, groups, managers, guardians, or delegations?
5. **Actions:** do read, update, delete, transfer, share, approve, and export have separate permissions?
6. **Ownership source:** from which data source are owner, tenant, and relationships read?
7. **Create/update:** how does the server assign owner; are sensitive fields protected from mass assignment?
8. **Queries:** are queries and pagination restricted by principal/relationship before returning data?
9. **Indirect access:** do files, exports, jobs, caches, search, and previews enforce the same policy?
10. **Revocation:** how quickly do share, delegation, and ownership changes take effect?
11. **Concurrency:** are ownership transfers and writes protected against race conditions?
12. **Audit:** are actor, old/new owner, resource, action, and necessary reason logged?
13. **Testing:** have you tested cross-user, IDOR, mass assignment, caching, bulk, and delegation?

## 19. Key Takeaways

- A JWT verifies identity/principal; it does not by itself prove ownership of an object.
- **Owner**, **creator**, **tenant owner**, **assignee**, **principal**, and **actor** can all be distinct entities.
- Never trust client-sent owner IDs or tenant IDs; fetch ownership attributes from an authoritative data source.
- Check each action separately; read permission does not automatically include update, delete, share, or ownership transfer.
- Shares and delegations are scoped, time-bounded, revocable permission relationships; they do not make the grantee an owner.
- Prevent IDOR/BOLA via per-object relationship checks rather than relying on unguessable IDs.
- Protect lists, pagination, caches, file downloads, export jobs, and all indirect access paths.
- Ownership or permission-relationship changes must be concurrency-controlled and audited.

**Technical references:** OWASP API Security Top 10 (2023), API1: Broken Object Level Authorization; OWASP Authorization Cheat Sheet; CWE-639 (Authorization Bypass Through User-Controlled Key); CWE-862 (Missing Authorization); NIST SP 800-162 (Guide to Attribute Based Access Control). These references supplement guidance on access control and attributes; concrete ownership, sharing, and delegation models must still be defined around each application's business rules.
