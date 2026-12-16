# User Roles, Access Permissions, and Resource Scope

In **VALIDATION_TESTING_TEST_DESIGN**, API testing must verify not only input data and response codes, but also permission to perform an action on the right resource. An API may receive a syntactically valid request and still have to reject it because the caller lacks permissions, holds an inappropriate role, or is accessing data outside their granted scope. Conversely, a user with an appropriate role may still be disallowed from acting on a specific resource if that resource belongs to someone else, another organization, or is in a state that forbids the operation.

Designing tests for roles, permissions, and resource scope requires separating three questions:

- **Who is calling?** The identity, roles, groups, and attributes of the subject.
- **Which action is permitted?** Permissions over the function or resource type.
- **On which target object?** Ownership, organization, tenant, relationship, and resource state scope.

A test checking only roles can miss cross-resource access bugs. A test checking only endpoint access can miss read or edit permissions on a sensitive field. Therefore, build a subject–action–resource matrix, seed data across multiple scopes, and test both allow and deny outcomes.

After this lesson, learners will be able to:

- Distinguish identity, role, permission, scope, and resource attributes.
- Translate access policies into test conditions and test cases with clear expectations.
- Design role–action–resource matrices.
- Test access control at function, object, and field levels.
- Detect horizontal access, vertical privilege escalation, and cross-tenant access.
- Test inherited permissions, delegated permissions, revoked permissions, and default-deny principles.
- Verify APIs do not leak data or produce side effects upon rejection.
- Combine example-based tests, decision tables, state testing, and contract testing.
- Maintain traceability from access policies to tests, evidence, and defects.

## 1. Distinguishing Identity, Role, Permission, and Scope

These concepts are closely linked yet cannot be used interchangeably.

| Concept | Meaning | Example |
|---|---|---|
| Identity | Subject executing the request | user-101 |
| Role | Group of responsibilities assigned to the subject | CUSTOMER, ACCOUNTANT, ADMIN |
| Permission | Specific action permitted | invoice.read, invoice.refund |
| Scope | Set of resources or context where permission takes effect | Organization ORG-10, project PRJ-7 |
| Subject attributes | Data used to make access decisions | department, region, employmentStatus |
| Resource attributes | Data describing the accessed object | ownerId, tenantId, classification |
| Policy | Rule deciding allow or deny | Order owner or accountant in same legal entity can view invoice |

### Role Does Not Equal Permission Across All Resources

The ACCOUNTANT role may have permission to read invoices within an assigned organization. That role does not automatically allow reading invoices across every organization in the system.

Example:

~~~text
subject.role = ACCOUNTANT
subject.organizationId = ORG-10

resource.type = INVOICE
resource.organizationId = ORG-20

Expected: DENY
~~~

The user has the right role, yet the resource lies outside the granted scope. This is why tests must check both permissions and scope.

### Function-Level, Object-Level, and Field-Level Permissions

- **Function-level permission:** whether the user may invoke the function or endpoint, such as creating an invoice or exporting a report.
- **Object-level permission:** whether the user may view or edit a specific record, such as invoice INV-100.
- **Field-level permission:** whether the user may view or modify a specific attribute, such as `bankAccountNumber` or `taxId`.

A request can pass function-level checks yet still require rejection at the object or field level.

## 2. Common Access Control Models

Access policies can be based on roles, attributes, or relationships between subjects and resources. A system may combine multiple models.

### Role-Based Access Control (RBAC)

RBAC assigns permissions to roles, then assigns roles to users:

~~~text
User -> Role -> Permission
~~~

Examples:

- CUSTOMER: `order.read.own`, `order.cancel.own`.
- ACCOUNTANT: `invoice.read`, `invoice.export` within organization scope.
- SUPPORT: restricted `customer.read` and `case.update`.
- ADMIN: user and configuration administration within assigned scope.

RBAC tests must check:

- Roles have their published permissions.
- Roles lacking permission are denied.
- Users with multiple roles receive the exact union of permissions per policy.
- Removed roles lose effect at the specified time.
- No unintended permissions exist via misassignment or inheritance.

Do not assume ADMIN has unrestricted access across every tenant. Administrator scope must still be specified.

### Attribute-Based Access Control (ABAC)

ABAC makes decisions based on attributes of the subject, resource, action, and context:

~~~text
allow =
    subject.department == resource.department
    AND subject.clearance >= resource.classification
    AND context.deviceCompliant
~~~

Attributes can include:

- Subject: department, region, employment status, verification level.
- Resource: tenant, owner, classification, status.
- Action: read, update, approve, delete.
- Context: time, device, network location, or session risk level.

ABAC tests must vary individual attributes and interacting combinations. Do not test only a single user with a fixed attribute set.

### Relationship-Based Access Control (ReBAC)

ReBAC relies on relationships between user and resource:

- Is the owner.
- Is a member of the group managing the resource.
- Has been shared access.
- Is the designated approver.
- Is the manager of the resource owner per confirmed hierarchy.

Example:

~~~text
allow invoice.read if
    user is invoice.owner
    OR user belongs to invoice.accountingGroup
~~~

Tests must check direct relationships, delegated relationships, removed relationships, and cross-tenant relationships.

### Combining Models

A policy may require multiple conditions simultaneously:

~~~text
role has invoice.read
AND user belongs to resource.tenant
AND (
    user is resource.owner
    OR user has delegated accounting relation
)
~~~

When multiple layers exist, write parenthesized expressions and build a decision table. Do not leave the test team to guess precedence or priority among policies.

## 3. Translating Access Policies into Test Conditions

A solid policy identifies subject, action, resource, scope, conditions, and rejection outcome.

### Policy Example

"Active users may view an invoice if they have the `invoice.read` permission and are either the order owner or hold accounting permission for the exact organization owning the invoice. Locked users are denied access."

Break into conditions:

| Condition ID | Condition | Data source |
|---|---|---|
| C1 | User is active | Account status |
| C2 | Account is not locked | Security status |
| C3 | Has `invoice.read` permission | Permission or role assignment |
| C4 | User is order owner | User-order relationship |
| C5 | Has accounting permission in organization | Role and scope |
| C6 | User's organization matches invoice organization | tenantId/organizationId |

Illustrative expression:

~~~text
ALLOW =
    C1
    AND C2
    AND C3
    AND (C4 OR (C5 AND C6))
~~~

This illustrates the stated policy. In real systems, confirm how roles and permissions combine, ownership relationships, organizational scope, and deny precedence.

### Identifying Concrete Actions

Do not lump all manipulations into one generic permission. Examples:

- `invoice.read`
- `invoice.export`
- `invoice.update`
- `invoice.approve`
- `invoice.refund`
- `invoice.delete`

A user may be allowed to read but not edit; or create a refund request without being allowed to approve that very request.

### Identifying Resources and Scope

Explicitly state the controlled resource:

- Invoice record.
- Collection of invoices belonging to an organization.
- Summary reports.
- Invoice attachments.
- Sensitive data fields within the invoice.

If an endpoint returns a list, verify every record is filtered by scope. Do not merely check that the endpoint returns HTTP 200.

## 4. Role–Action–Resource Matrix

An access matrix helps uncover missing permissions, over-provisioned permissions, and untested scopes.

Suppose the system has these roles:

- CUSTOMER: view and cancel own orders when order state allows.
- ACCOUNTANT: view and export invoices within assigned organization.
- SUPPORT: view restricted info and update support cases.
- ORG_ADMIN: manage users within own organization.

### Function Permission Matrix

| Action | CUSTOMER | ACCOUNTANT | SUPPORT | ORG_ADMIN |
|---|---|---|---|---|
| order.read | Yes, own orders | By extra permission | Restricted by case | Per org policy |
| order.cancel | Yes, when eligible | Not by default | Not by default | Per org policy |
| invoice.read | By permission and relation | Yes within scope | Not by default | Per org policy |
| invoice.export | Not by default | Yes within scope | No | Per org policy |
| user.manage | No | No | No | Yes within own org |
| case.update | No | Not by default | Yes per assignment | Yes if policy allows |

"Yes" in the matrix does not replace scope conditions. For instance, an ACCOUNTANT with `invoice.read` must still be denied when the invoice belongs to another organization.

### Resource and Scope Matrix

| Subject | Resource | Relation/scope | Expected |
|---|---|---|---|
| CUSTOMER-A | A's order | Owner | Allow if state permits |
| CUSTOMER-A | B's order | Not owner | Deny |
| ACCOUNTANT-10 | ORG-10 invoice | Same organization | Allow if permitted |
| ACCOUNTANT-10 | ORG-20 invoice | Different organization | Deny |
| ORG_ADMIN-10 | ORG-10 user | Same tenant | Allow per permission |
| ORG_ADMIN-10 | ORG-20 user | Different tenant | Deny |

### Matrices Must Cover Negative Permissions

For every sensitive action, create at least one case where:

- Subject has permission and valid scope.
- Subject has permission but wrong scope.
- Subject has valid scope but lacks permission.
- Subject holds a different role.
- Subject is unauthenticated.
- Subject is locked or permission was revoked.

These cases separate authentication failures from authorization failures.

## 5. Testing at Three Levels: Function, Object, and Field

An API may enforce permissions at multiple levels. Test design must check whether each level is protected.

### Function-Level Authorization

Verify whether the user may call the function:

- CUSTOMER calls a user administration endpoint.
- SUPPORT calls a refund endpoint.
- Unauthenticated caller invokes an endpoint requiring login.
- User with a valid role lacks the specific permission.

Expectations must follow policy: deny, produce no side effects, and return responses per contract.

### Object-Level Authorization

Verify permission per individual record:

- User A reads A's order.
- User A attempts swapping the ID to B's order.
- ACCOUNTANT in ORG-10 accesses an ORG-20 invoice.
- Shared user accesses a document within the grant window.
- Revoked sharing relationship.

A common defect occurs when an endpoint checks function access yet fails to check permissions on the client-supplied object ID. Tests must swap resource IDs in path, query, body, and nested references if supported by the API.

### Field-Level Authorization

Verify read or write permissions on individual fields:

- CUSTOMER can view shipping address but not internal notes.
- SUPPORT views only masked personal data.
- ACCOUNTANT can update reference codes but cannot alter approved amounts.
- Clients cannot alter `ownerId` or `tenantId` to transfer ownership.

Expectations must verify:

- Are sensitive fields exposed in responses?
- Are forbidden-to-edit fields rejected or ignored?
- Does stored data after the request change unexpectedly?

### Do Not Check Only Responses

If an API rejects a request yet wrote data before checking permissions, that is still a defect. During authorization testing, verify no unauthorized record changes, messages, transactions, or side effects occurred.

## 6. Horizontal Access, Vertical Privilege Escalation, and Cross-Tenant Access

These defect patterns guide targeted test creation.

### Horizontal Access

A user with an equivalent role level accesses another user's data:

- CUSTOMER-A replaces their `orderId` with CUSTOMER-B's `orderId`.
- User changes `invoiceId` in the URL to view another user's invoice.
- User downloads an attachment using an ID outside shared resources.

Tests must seed at least two users with the same role and two separate sets of resources. Having only one user in fixtures will not catch horizontal access bugs.

### Vertical Privilege Escalation

A lower-privileged user performs an action reserved for higher roles:

- CUSTOMER calls an admin endpoint.
- SUPPORT self-approves a refund.
- ACCOUNTANT modifies user permissions.
- Regular user accesses an organization-wide export feature.

Tests must call endpoints directly rather than just checking whether UI buttons are hidden. Clients are not a trusted security boundary.

### Cross-Tenant Access

A user in tenant A accesses tenant B's data:

- Changing `tenantId` in path or body.
- Using a resource ID from another tenant.
- Querying lists with filters or searches missing tenant conditions.
- Downloading files via URLs saved from another tenant.
- Sending messages or callbacks containing a `tenantId` mismatching the subject.

Tests must cover read, write, search, export APIs, and background jobs. A list endpoint might filter tenants correctly while the detail endpoint still contains a bug.

### Avoiding Disclosing Resource Existence

Some systems return the same response for non-existent resources and existing-but-unauthorized resources to prevent information disclosure. If mandated by contract, tests must verify consistent responses and zero leakage via body, headers, or response times exceeding defined bounds.

Do not impose the same HTTP code across every product; follow the actual API contract.

## 7. Ownership, Sharing, and Delegation

Permissions can derive from ownership, direct sharing, groups, or temporary delegation.

### Owner Permissions

Test:

- Owner reads own resource.
- Owner edits resource when state allows.
- Other users with the same role cannot edit that resource without a valid relationship.
- Ownership transfer changes scope per policy.
- Deleting or disabling the owner handles the resource per rules.

### Direct Sharing

Test:

- Share recipient can perform the exact granted action.
- Read-only share recipient cannot modify.
- Expired share is no longer valid.
- Revoking a share removes access at the specified time.
- Sharing does not bypass tenant or data classification limits if forbidden by policy.

### Delegation

Delegation must clarify:

- Who delegates?
- Who receives delegation?
- Which actions are delegated?
- On which resources or scope?
- Valid from when to when?
- Can it be sub-delegated?
- When the original permission is revoked, what happens to the delegated permission?

For example, user A delegates invoice approval to B within one organization for a time window. Tests must check inside scope, outside scope, before start time, right at expiration, and after revocation.

### Inherited Permissions

If permissions are inherited from groups or organizational hierarchy, verify:

- Group members receive the right permissions.
- Leaving the group revokes permissions per policy.
- Permissions from multiple groups merge properly.
- Whether an explicit deny overrides an allow.
- Whether organizational hierarchy changes affect child resources.

Never assume deny always beats allow or vice versa. Policy must specify precedence rules.

## 8. Default Deny and Handling Undefined Cases

For protected actions, when the system cannot verify permission, policy usually dictates safe handling. The common approach is granting no access without an affirmative basis (default deny).

Scenarios to test:

- No token.
- Expired token or invalid signature.
- Subject has no role.
- Permission does not exist or is not loaded.
- Missing tenant context.
- Resource lacks a valid owner or tenant.
- Authorization service times out.
- Permission cache cannot be verified.
- Policy-critical attribute is `null` or undefined.

Expectations must align with the contract and security policy. Do not force every dependency error into the exact same response if the system specifies otherwise; however, verify errors never result in unintended access grants.

### Distinguishing Authentication and Authorization

| Scenario | Question | Typical contract outcome |
|---|---|---|
| No valid identity | Who is calling? | Require authentication |
| Valid identity, missing permission | Allowed to do this action? | Deny access |
| Has permission, resource out of scope | Permitted on this object? | Deny |
| Valid token, revoked session | Is session still valid? | Deny per policy |
| Unable to evaluate policy | Enough basis to allow? | Handle per published fail-safe rule |

Specific HTTP codes like 401, 403, or resource-concealing responses must be checked against the API contract rather than inferred solely from scenario names.

## 9. Permissions Changing Over Time and State

Permissions are not necessarily static throughout a session. Roles can be added, revoked, or expire; resources can transition to states where actions are no longer permitted.

### Role or Permission Changes

Test:

1. User logs in while holding permission.
2. Administrator revokes permission.
3. User calls the API again using the current session.
4. User starts a new session and retries.

Expectations must state when permissions are re-evaluated and any maximum cache TTL if applicable.

### Permissions by Resource State

Examples:

- Orders can be canceled only when PENDING.
- Invoices can be edited only when DRAFT.
- Reports can be exported only after completion.
- Refund requests can be approved only after payment capture.

Holding function permission is not enough; resource state must also qualify.

### Race Conditions Between Check and Action

A risk exists where permissions or state change after checking yet before writing data:

- User had permission at policy check, yet permission was revoked before commit.
- Order was DRAFT during check, yet someone else approved it before update.
- Resource belonged to tenant A on read, yet ownership changed before write.

For sensitive actions, integration or concurrency tests may need to verify that authorization checks and updates are suitably protected via transactions, versioning, or synchronization.

## 10. Decision Tables for Access Policies

Decision tables help test condition combinations and uncover missed scenarios.

Suppose:

- A: account is active.
- B: account is not locked.
- C: has `invoice.read` permission.
- D: is order owner.
- E: has accounting permission in organization.
- F: user's organization matches invoice organization.

Policy:

~~~text
ALLOW = A AND B AND C AND (D OR (E AND F))
~~~

### Compact Decision Table

| Test | A | B | C | D | E | F | Expected |
|---|---|---|---|---|---|---|---|
| TC-ACL-01 | Yes | Yes | Yes | Yes | No | No | Allow |
| TC-ACL-02 | Yes | Yes | Yes | No | Yes | Yes | Allow |
| TC-ACL-03 | Yes | Yes | Yes | No | Yes | No | Deny |
| TC-ACL-04 | Yes | Yes | Yes | No | No | Yes | Deny |
| TC-ACL-05 | No | Yes | Yes | Yes | No | No | Deny |
| TC-ACL-06 | Yes | No | Yes | Yes | No | No | Deny |
| TC-ACL-07 | Yes | Yes | No | Yes | No | No | Deny |
| TC-ACL-08 | Yes | Yes | Yes | No | No | No | Deny |

Rows focus on allowing branches and individual blocking conditions. Full suites can expand as needed, especially with inherited permissions, deny overrides, or resource states.

### Testing Permission Variants

Do not toggle only Boolean flags. Seed realistic relational data:

- Two users with the same role in different tenants.
- One user with two roles.
- One user with direct permissions and group permissions.
- One user who is both owner and holds delegated permission.
- One user with an expired permission.

This uncovers defects in attribute joining and data linking, not merely logical expression bugs.

## 11. Testing APIs for Lists, Search, and Export

List access permissions carry different risks than single-record access. An endpoint might filter scope incorrectly or leak total resource counts.

### Lists

Create data across at least two subjects or tenants:

- User A has three invoices in ORG-10.
- User B has two invoices in ORG-20.
- ACCOUNTANT-10 has scope ORG-10 only.

Expected:

- ACCOUNTANT-10's list contains only ORG-10 invoices.
- Total count and pagination metadata do not disclose ORG-20 counts if isolation is required by contract.
- Filters, sorts, and cursors do not leak out-of-scope records.

### Search

Test:

- Searching by ID of an out-of-scope resource.
- Searching strings matching records in two tenants.
- Combining filters and sorts.
- Using a cursor or page token created in another tenant.
- Search fields containing sensitive data.

### Export

Exports often aggregate many records and run asynchronously:

- Users can export only granted scope.
- Exported files contain no out-of-scope records.
- Download URLs cannot be used for cross-tenant access.
- Permissions revoked before download are handled per policy.
- Temporary files and background jobs do not bypass initial or download-time permission checks if required by contract.

Do not verify only that the export initiation API succeeds. Read or parse the file contents and verify data scope.

## 12. Field-Level Testing and Mass Assignment

An API accepting an update object may allow clients to submit fields they are not allowed to alter. If the server binds the entire payload into the model, users could alter owner, role, tenant, or internal state.

### Fields Requiring Control

- `ownerId`.
- `tenantId` or `organizationId`.
- `role` and `permissions`.
- `approvalStatus`.
- `paymentStatus`.
- `isAdmin` or privilege flags.
- `createdBy`, `approvedBy`, and audit fields.

### Testing Mass Assignment

1. Create a regular user permitted to edit their own profile.
2. Send a valid request updating `displayName`.
3. Add `role`, `tenantId`, or `isAdmin` fields to the body.
4. Read data back via API or authorized storage evidence.

Expected:

- Only permitted fields change.
- Sensitive fields are rejected or ignored per contract.
- Role, tenant, and owner do not change.
- Audit logs do not record an unauthorized privilege change.

If the contract mandates returning an error for disallowed fields, tests must verify the error code and absence of partial updates. If the contract permits ignoring extra fields, verify sensitive stored data remains unchanged.

## 13. Verifying Responses and Preventing Data Leakage

A rejected request can still leak data through responses or side channels.

Check:

- Body contains no sensitive fields.
- Headers expose no tokens or internal identifiers outside contract.
- Error messages do not reveal another user's resources if concealment policy applies.
- Response returns no partial object before rejecting.
- Metadata, pagination, and counts leak no out-of-scope data.
- URLs, logs, and correlation data contain no secrets.

If requirements specify response-time consistency or anti-enumeration, test timing using sound statistical methods. A single timing sample is insufficient to prove a side channel.

### Verifying Zero Side Effects

After an authorization failure, verify:

- No records created or edited.
- No business messages emitted.
- No impactful gateways called.
- No balances, inventory, or states altered.
- No unexpected export files or download URLs created.

This is an essential part of expected results, not merely checking HTTP codes.

## 14. Test Case Templates and Traceability Matrix

### Access Policy Specification Template

| Field | Content |
|---|---|
| Policy ID | Policy identifier |
| Subject | User, service account, or group |
| Role/Permission | Required roles and permissions |
| Action | Concrete action |
| Resource type | Type of resource |
| Resource scope | Owner, tenant, organization, or relation |
| Context | State, time, device, or extra conditions |
| Allow rule | Conditions allowing access |
| Deny rule | Conditions denying access and precedence |
| Failure response | Response per API contract |
| Side effects | Permitted or forbidden impacts |

### Test Case Template

~~~text
Test ID:
Name:
Policy ID:
Requirement / Rule / Risk ID:

Subject:
- User ID:
- Roles:
- Permissions:
- Tenant / Organization:
- Account state:

Action:
Resource:
- Resource ID:
- Owner:
- Tenant / Organization:
- Resource state:

Context:
Preconditions:
Request:
1.
2.

Expected:
- Authorization decision: ALLOW / DENY
- HTTP/API response per contract:
- Permitted response fields:
- Data state:
- Side effects:
- Audit evidence:

Related test:
~~~

### Example Traceability Matrix

| Policy / Requirement | Risk | Test ID | Evidence |
|---|---|---|---|
| POLICY-INV-READ-01 | Out-of-org invoice access | TC-ACL-03 | Request denied; content unexposed |
| POLICY-ORDER-OWNER-01 | Horizontal order access | TC-ACL-09 | User A cannot read User B's order |
| POLICY-ADMIN-01 | Vertical privilege escalation | TC-ACL-10 | CUSTOMER cannot invoke user.manage |
| POLICY-TENANT-01 | Cross-tenant access | TC-ACL-11 | Cannot read, edit, or export other tenant data |
| POLICY-FIELD-01 | Mass assignment | TC-ACL-12 | role, ownerId, and tenantId unchanged |
| POLICY-REVOKE-01 | Stale permission still valid | TC-ACL-13 | Post-revocation requests handled within policy window |

These IDs are illustrative examples. Projects must use actual policy, test, and risk identifiers.

## 15. Common Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Testing only roles | Misses scope and resource relationships | Check subject, action, resource, and context |
| Testing only hidden UI buttons | API can still be called directly | Call endpoints directly with multiple identities |
| Using only one user in fixtures | Fails to catch horizontal access | Seed multiple independent users and resources |
| Not creating a second tenant | Misses data isolation bugs | Use at least two tenants in test scope |
| Testing only GET | Misses edits, deletes, exports, and side effects | Test every sensitive action |
| Checking only HTTP status | Misses leaked data or partial updates | Inspect body, storage, events, and side effects |
| Letting client specify owner or tenant | Vulnerable to mass assignment | Enforce sensitive fields at server boundary |
| Assuming ADMIN is always global | Misses admin scope restrictions | Specify scope per role |
| Not testing permission revocation | Old sessions retain off-policy access | Test current session, new session, and cache |
| Not defining deny precedence | Outcome depends on implementation | Document how allow/deny conflicts resolve |
| Testing only single-record endpoints | Misses list and export filtering bugs | Test lists, search, pagination, and files |
| Not checking side effects on denial | Denied request still mutates data | Verify state and outbound calls |

## 16. Test Design Process for Roles, Permissions, and Scope

1. **Read policies:** identify requirement sources, roles, permissions, scope, and exceptions.
2. **Separate subject–action–resource:** state clearly who does what to which object.
3. **Identify model:** RBAC, ABAC, ReBAC, or hybrid.
4. **Write conditions:** use parenthesized expressions and define deny precedence.
5. **Build matrices:** cover roles, actions, resource owners, and tenants.
6. **Create multi-subject fixtures:** at least two users and two scopes when testing isolation.
7. **Design tests by level:** function, object, and field levels.
8. **Add state variants:** locked accounts, revoked permissions, expirations, owner changes, and resource states.
9. **Check responses and side effects:** verify no data leakage or unauthorized changes.
10. **Trace and maintain:** link Policy ID, Requirement ID, Risk ID, Test ID, and defects.

## 17. Pre-Completion Checklist

- [ ] Identity, role, permission, scope, and attributes are clearly distinguished.
- [ ] Policies define subject, action, and resource.
- [ ] RBAC, ABAC, or ReBAC models match actual rules.
- [ ] Allow, deny, and precedence order are specified.
- [ ] Role–action–resource matrices include both allow and deny cases.
- [ ] Appropriate function-level, object-level, and field-level tests exist.
- [ ] At least two subjects or two tenants test isolation when needed.
- [ ] Horizontal access and vertical privilege escalation tests exist.
- [ ] Ownership, sharing, delegation, and inheritance tests exist if supported.
- [ ] Revoked permissions, expirations, and resource state changes are tested.
- [ ] Direct API requests are tested without relying on UI.
- [ ] Responses leak no out-of-scope data.
- [ ] Rejections create no side effects or partial updates.
- [ ] Sensitive fields resist mass assignment.
- [ ] Lists, search, pagination, and exports obey scope.
- [ ] Tests trace to policies, requirements, risks, and evidence.

## Conclusion

Testing roles and access permissions must simultaneously verify identity, action, and resource scope. RBAC, ABAC, and ReBAC provide ways to express policies; subject–action–resource matrices turn policies into systematic tests. By testing at function, object, and field levels—while covering horizontal access, privilege escalation, tenant isolation, permission revocation, and side effects—test suites catch authorization flaws that checking only roles or status codes would miss.
