# Designing RBAC for Admins

An administration portal typically concentrates high-impact operations: creating accounts, unlocking users, granting permissions, exporting data, and modifying configurations. If every operator receives an `ADMIN` role, a single compromised account can open a path to the entire system.

This practice lab builds a Role-Based Access Control (RBAC) design for the admin portal of a SaaS service. The goal is to translate real tasks into explainable, testable, and revocable permissions while preventing administrators from self-escalating or accessing the wrong organization. The design encompasses the permission-granting lifecycle, backend control points, and audit evidence; it is not merely a list of roles on the UI.

## 1. Context and Practice Lab Deliverables

Assume the service has multiple customer organizations, called tenants. Each tenant has end users and its own administration team. The provider's support staff sometimes need to assist a designated tenant. Security and audit personnel hold responsibilities independent from day-to-day operations teams.

Initial business requirements are:

- Support staff may look up accounts and terminate sessions during incident handling, but may not grant admin roles or bulk-export data.
- User managers may create, lock, and unlock users within their own tenant. They may not change their own admin roles.
- Access managers may request granting or revoking roles from an approved catalog. They may not self-approve their own requests.
- Auditors may read permission-change history, but may not modify accounts or delete logs.
- Sensitive permissions have expiration, an independent approver, and must be revocable when no longer needed.
- Platform administration privileges do not arise merely because someone holds administrative privileges within a tenant.

After this lesson, learners must produce five deliverables: a permission catalog, a role–permission matrix, a scoped assignment model, an access decision flow, and a test suite including denied cases. These deliverables must describe the exact same policy, avoiding situations where documentation says one thing while the API enforces another.

## 2. Separating Authentication from Authorization

Authentication answers who sent the request and whether the login session is valid. Authorization answers whether that person is permitted to perform a specific action on a specific resource at the current moment.

Successful login, completing MFA, or possessing a valid token is not sufficient to be granted administrative permissions. MFA raises confidence in the authentication session; it does not create permissions by itself. Conversely, an active assignment has no validity if the account has been locked or the session has been revoked.

In this design, an allow decision must simultaneously satisfy these condition groups:

```text
ALLOW = valid session
        AND active account
        AND valid assignment
        AND role contains required permission
        AND scope covers resource
        AND additional operation conditions satisfied
```

Additional conditions may include recent re-authentication, independent approval, or not acting upon oneself. The mapping user → role → permission is RBAC; checking tenant, time, and the relationship between actor and target are accompanying constraints. Explicitly stating this combination avoids expecting that a role name alone can describe the entire policy.

Deny by default. If an API lacks a declared permission, cannot locate the resource, or cannot evaluate the policy, the administrative operation must not be implicitly permitted.

## 3. Building Permissions from Business Actions

Permissions should represent specific, stable, and verifiable capabilities. Do not use `admin.access` for everything or tie policies to UI button names.

An initial catalog may include:

| Permission | Meaning | Limits to Specify Clearly |
|---|---|---|
| `user.read` | View account profile for operations | Allowed fields only; sensitive data masked |
| `user.create` | Create end users | Does not carry permission to grant admin roles |
| `user.update_profile` | Edit allowed profile fields | Cannot edit privilege status or internal security fields |
| `user.suspend` | Lock end users | Within tenant only; admin handling via separate process |
| `user.reactivate` | Reopen end users | Does not automatically restore revoked admin assignments |
| `session.revoke` | Terminate target user's sessions | Subject and scope constraints apply |
| `access.request` | Create admin role change request | Restricted by requestable role catalog |
| `access.approve` | Approve valid requests | Cannot approve requests created by oneself or benefiting oneself |
| `access.revoke` | Revoke assignments within delegated scope | Must not be used to seize administrative control |
| `audit.read` | Read administrative history | Excludes modifying or deleting records |
| `report.export` | Export a defined dataset | Read permission does not imply export permission |

Do not create per-account permissions, such as `user.123.read`. Permissions describe the type of action; resource ID and tenant are inputs to scope checking.

Generic update endpoints must be analyzed carefully. If `PATCH /users/{id}` accepts `displayName`, `status`, and `adminRole`, checking only `user.update_profile` can turn profile editing into a privilege escalation path. Endpoints can be split by action, or an allowlist of fields and per-field-group permission checks can be applied. The backend must reject unauthorized fields even if the UI does not display them.

## 4. Defining Roles by Responsibility

A role is a set of permissions serving a job responsibility. Before creating a new role, answer: who needs it, for what work, over what scope, and when must it be revoked?

For this practice lab, select the following roles:

| Role | Responsibility | Usage |
|---|---|---|
| `SUPPORT_AGENT` | Look up and assist login sessions | Assigned per supported tenant |
| `USER_OPERATOR` | Manage end-user lifecycle | Assigned within one tenant |
| `ACCESS_MANAGER` | Request permission grants and revocations per policy | May not self-approve |
| `ACCESS_APPROVER` | Approve permission changes | Independent from requester and recipient |
| `AUDITOR` | Read audit evidence | Cannot alter configuration or users |
| `REPORT_EXPORTER` | Export approved reports | Granted temporarily for specific needs |

Avoid naming a role `SUPER_ADMIN` and using it as an everyday shortcut. Emergency privileges are handled in a separate workflow with explicit scope and expiration, rather than placed in a default role for team leads.

Permission matrix for the first version:

| Permission | Support | User operator | Access manager | Approver | Auditor | Exporter |
|---|:---:|:---:|:---:|:---:|:---:|:---:|
| `user.read` | ✓ | ✓ | — | — | — | — |
| `user.create` | — | ✓ | — | — | — | — |
| `user.update_profile` | — | ✓ | — | — | — | — |
| `user.suspend` | — | ✓ | — | — | — | — |
| `user.reactivate` | — | ✓ | — | — | — | — |
| `session.revoke` | ✓ | ✓ | — | — | — | — |
| `access.request` | — | — | ✓ | — | — | — |
| `access.approve` | — | — | — | ✓ | — | — |
| `access.revoke` | — | — | ✓ | — | — | — |
| `audit.read` | — | — | ✓ | ✓ | ✓ | — |
| `report.export` | — | — | — | — | — | ✓ |

A ✓ mark only confirms the role holds the permission. It does not confirm the role holder may act on every target. For example, `USER_OPERATOR` holds `user.suspend`, yet this lesson's policy only permits locking end users, not locking administrators who control the tenant.

`ACCESS_APPROVER` needs to read assigned request details to decide. This capability belongs to the approval workflow with minimal displayed data; it does not mean freely browsing all user profiles. Similarly, `REPORT_EXPORTER` only exports the exact granted report type, not implicitly reading all data via other APIs.

In the first version, the role and permission catalog is maintained by a central policy governance team; tenants cannot modify role definitions themselves. If supporting custom roles later, design role-editing permissions, restrict which permissions may enter a role, and analyze impacts on all existing assignments. Checking permissions only at role assignment time is insufficient if role definitions can be edited afterward.

## 5. Binding Roles with Scope and Expiration

An assignment needs more than a `userId`–`roleId` pair. A minimal model should represent:

```text
RoleAssignment
  assignmentId
  subjectId
  roleId
  scopeType
  scopeId
  validFrom
  expiresAt
  revokedAt
  grantedBy
  requestId
  policyVersion
```

Example of a support agent working in tenant A:

```json
{
  "assignmentId": "ra-1042",
  "subjectId": "staff-17",
  "roleId": "SUPPORT_AGENT",
  "scopeType": "TENANT",
  "scopeId": "tenant-a",
  "validFrom": "2027-01-10T08:00:00Z",
  "expiresAt": "2027-01-10T12:00:00Z",
  "revokedAt": null,
  "grantedBy": "access-workflow",
  "requestId": "ar-208",
  "policyVersion": "rbac-v1"
}
```

Timestamps in the example only illustrate data. In implementation, the system must standardize how timestamps are stored and compared, usually UTC controlled by the server. An assignment is valid when `validFrom <= now < expiresAt` and not yet revoked; do not wait for a cleanup job to run before treating an assignment as expired.

A user belonging to tenant A and tenant B may receive different roles in each place. Never merge all roles into a global set and lose scope. Nor infer that `TENANT_ADMIN` implies platform administration.

If platform scope is needed, it must have its own scope type, permissions, and granting workflow. Do not interpret `scopeId = null` as "all tenants"; missing data must be denied. For tenant-scoped assignments, the system must confirm the tenant is still active and the recipient remains eligible to hold that assignment.

## 6. Checking Scope from the Actual Resource

A request whose URL path contains `tenant-a` does not prove the inner resource belongs to tenant A. An attacker can replace `userId` with an ID of someone in tenant B or send a forged `tenantId` in the body.

An appropriate processing sequence is:

1. Authenticate the session and determine `subjectId` from trusted context.
2. Load or query the resource with the corresponding tenant condition from the data store.
3. Determine the required permission from the API action.
4. Find valid assignments of the subject in the exact scope.
5. Verify target, approval, and authentication session constraints.
6. Execute the change and record decision evidence.

Example tenant-constrained query:

```sql
SELECT id, tenant_id, account_type, status
FROM users
WHERE id = :target_user_id
  AND tenant_id = :authorized_tenant_id;
```

`:authorized_tenant_id` must be determined after verifying tenant context and assignments. A value taken directly from the body without verification does not become trustworthy merely by being placed in a parameterized query.

Similar checks must apply to lists, searches, record counts, export files, background jobs, and child resources. Protecting a single-user edit endpoint while letting a list endpoint return the whole tenant remains an authorization flaw.

## 7. Separation of Duties and Preventing Self-Escalation

RBAC typically aggregates permissions from multiple roles. That is convenient but can nullify separation-of-duties intent. If the same person both creates and approves a request, two different role names provide no independent control.

In the practice lab, apply two layers of constraints:

- Static separation: do not simultaneously assign `ACCESS_MANAGER` and `ACCESS_APPROVER` to the same subject within the same tenant.
- Dynamic separation: the approver of a request must differ from the requester and differ from the recipient, even if they hold another valid assignment.

Dynamic constraints remain necessary because roles can change after a request is created. Do not compare roles only when creating the request; check current identity and permissions both at approval and at execution.

`access.request` does not permit requesting arbitrary roles. Clear delegation policy must be added:

```text
ACCESS_MANAGER at tenant T:
  may request SUPPORT_AGENT and USER_OPERATOR at T
  may request REPORT_EXPORTER at T with bounded duration
  may not grant platform admin roles
  may not grant ACCESS_MANAGER or ACCESS_APPROVER via normal flow
  may not alter own assignments
```

Roles that control access permissions must have their own governance workflow, handled by policy owners and authorized approvers. If an access manager can grant access manager to a second account they control, a simple "cannot grant to self" rule still fails to stop privilege escalation.

Revoking permissions is also a sensitive action. Do not let a regular access manager revoke all approvers or the last administrator and monopolize a tenant. Revoking lower delegated roles may be permitted, whereas changing access-control roles must go through an independent process. For the last administrator, check the constraint inside the same transaction so two parallel requests cannot both pass checks and leave the tenant without administrators.

## 8. Designing the Permission-Granting Lifecycle

Sensitive permission-granting flows should have clear states:

```text
REQUESTED → APPROVED → APPLIED
     │           │
     ├→ REJECTED ├→ EXPIRED
     └→ CANCELED └→ CANCELED
```

Once created, an assignment has its own lifecycle: active, expired, or revoked. Approval request expiration and assignment expiration are two distinct timestamps.

A request must store recipient, role, scope, duration, rationale, and content version. Approval must bind to that exact version. If the requester switches the role from `SUPPORT_AGENT` to `REPORT_EXPORTER` after approval, the old approval is no longer valid.

When transitioning to `APPLIED`, the provisioning service must re-verify:

1. Request is still valid, uncancelled, and not previously applied.
2. Requester and approver still hold necessary authority.
3. Recipient is still active and eligible within the tenant.
4. Role, scope, and duration fall within current delegation limits.
5. No violation of separation of duties or self-acting conditions.
6. Request version matches the approved version.

Creating the assignment and transitioning request state must be protected by a transaction or equivalent mechanism. A unique key on `requestId` prevents retries from granting duplicates. When checking role conflicts, handle concurrency so two requests granting two conflicting roles cannot both apply against stale state.

Automated execution services use separate workload identities with restricted permissions. Running in the background does not permit bypassing policy; the workload only realizes an already verified decision and must retain links to the original subject, request, and approval.

## 9. Placing Controls in the Backend

Hiding buttons or menus improves usability, but creates no security boundary. Users can call APIs directly, modify requests, or use other clients.

Two technical roles should be distinguished:

- Policy enforcement point receives requests, invokes permission checks, and blocks operations if unauthorized.
- Policy decision component evaluates sessions, assignments, roles, scopes, and relevant constraints.

The following example is Java pseudocode to illustrate flow, not a complete framework implementation:

```java
void suspendEndUser(AuthContext auth, TenantId tenantId, UserId userId) {
    transaction.run(() -> {
        authService.requireActiveSession(auth);

        User target = users.findForUpdate(tenantId, userId)
            .orElseThrow(ResourceUnavailable::new);

        Decision decision = authorization.evaluate(
            auth,
            "user.suspend",
            target,
            clock.instant()
        );

        decision.requireAllowed();
        accountPolicy.requireEndUser(target);
        accountPolicy.requireDifferentSubject(auth.subjectId(), target.id());

        target.suspend();
        users.save(target);
        auditOutbox.appendSuspension(auth, target, decision);
    });
}
```

Denied checks need to emit security events on an appropriate path. In the example, the outbox for successful changes is written inside the transaction; when the transaction rolls back on denial, one cannot expect a record inside that same transaction to survive. A separate denial-event channel and a clear logging-failure policy are needed.

A controller permission-check annotation helps reduce duplication, yet is insufficient if the service is also invoked from scheduled jobs, message consumers, or internal APIs. Place controls at the business boundary where real resources are known, while also using API-edge checks as needed. Never pass `isAdmin=true` from the client down to the service as a trusted authorization result.

## 10. Managing Permission Changes and Caching

Embedding roles inside a token and trusting the token until expiration introduces revocation latency. An administrator whose assignment was revoked could continue using an old token if the API does not check current permission state.

The design must specify revocation latency requirements per operation class. For example, changing assignments can increment the subject's `authorizationVersion`; APIs compare the token or cache version against the server-managed version. On mismatch, the system reloads permissions or requires re-establishing the session per policy.

For sensitive administrative operations, checking permissions directly from the current source right before execution can be required. If caching, cache keys must include subject, tenant, policy version, and decision-affecting data; TTL must not exceed the earliest relevant assignment expiration.

Cache invalidation notifications reduce latency, but notifications themselves can be lost. Versioning, bounded TTLs, or authoritative-source reconciliation are needed to meet published revocation commitments. Do not promise "instant revocation" if the architecture only evicts cache via an unacknowledged event.

Long-running report export tasks must check permissions at job creation, processing start, and result download. If permission is revoked mid-flight, the system needs a policy to halt or block result delivery; do not treat the check at queue submission as sufficient for all subsequent steps.

## 11. Handling Multiple Roles and Inheritance

In an additive allow model, a user holding `SUPPORT_AGENT` and `AUDITOR` receives the union of both roles' permissions within the matching scope. Separation-of-duties and scope constraints must still be verified after determining candidate permissions.

Do not introduce "deny" rules into roles arbitrarily. If one role allows and another role denies the same action, the system must define an explicit precedence order. For the first version of the practice lab, choose a simple model: roles only grant permissions; mandatory guardrails can deny regardless of which role granted the permission. Lacking a matching permission also results in deny.

Role inheritance reduces duplication, yet makes explaining permissions harder. If used, the inheritance graph must be acyclic, must not mix tenant and platform scopes, and must display effective permissions. This practice lab chooses flat roles for easier verification; do not add inheritance merely because role names appear hierarchical.

Every role modification must identify the set of affected assignments. Adding `report.export` to an existing role grants extra permission to everyone currently holding that role, not merely editing one config record. Therefore, modifying role definitions must be reviewed, approved, and audited like real permission changes.

## 12. Emergency Access

Situations may arise where normal approvers are unavailable or access must be restored during an incident. Emergency access processes must be designed upfront, with an identifiable subject, strong authentication, short duration, clear scope, and immediate alerts upon activation.

Avoid shared accounts whose password is known by multiple people whenever possible. Evidence must show who activated it, for what reason, which actions were permitted, and when privileges automatically expired. Post-incident review must have an accountable owner and must not be self-certified as complete by the user who exercised the privilege.

Emergency access should also not disable all tenant controls, logging, and data protections by default. If a normal condition is waived during an emergency, that exception must be precisely described and still leave an audit trail. Never implement a `bypassAuthorization` flag passable from a client request.

## 13. Logging to Explain Decisions

A log entry reading "admin edited user" is far too sparse. For privileged changes or sensitive operations, evidence should suffice to answer who, did what, to which resource, in which tenant, based on which permission, and with what outcome.

Example successful authorization event:

```json
{
  "eventType": "ADMIN_ACTION_AUTHORIZED",
  "actorId": "staff-17",
  "tenantId": "tenant-a",
  "action": "session.revoke",
  "resourceType": "USER",
  "resourceId": "user-315",
  "assignmentIds": ["ra-1042"],
  "policyVersion": "rbac-v1",
  "decision": "ALLOW",
  "reasonCode": "ACTIVE_SCOPED_PERMISSION",
  "correlationId": "req-712"
}
```

For deny decisions, use reason codes such as `SCOPE_MISMATCH`, `ASSIGNMENT_EXPIRED`, `SELF_APPROVAL_FORBIDDEN`, or `MISSING_PERMISSION`. Public responses can keep details minimal to avoid revealing resource existence; internal logs store details under appropriate access control.

Do not log passwords, secrets, tokens, or entire sensitive profiles. Holders of `audit.read` may only view assigned scopes and must not modify evidence. Role and assignment changes should include before–after data or controlled diffs, linked to requests and approvals. Successful recording must stay consistent with data changes; an outbox is one way to organize event dispatch, not a standalone guarantee that the final log store is tamper-resistant.

## 14. Policy-Driven Test Suite

Do not only test that an admin can perform operations. The critical part is proving unauthorized actors are denied and data remains untouched.

| Test Case | Setup and Action | Outcome to Observe |
|---|---|---|
| Right permission, right tenant | Support with valid assignment at A revokes end user A's session | Allowed; target session revoked; matching event emitted |
| Cross-tenant | Same support sends tenant B user ID in A's request | Denied or not-found per policy; no impact in B |
| Missing permission | Support calls role-granting API | Denied; no assignment created |
| Tenant spoofing | Client modifies `tenantId` in body | Verified scope unchanged; other tenant unaffected |
| Self-approval | Request creator also sends approve command | Denied even with valid auth session |
| Approve for self | Approver is the assignment recipient | Denied per dynamic separation |
| Conflicting roles | Two concurrent requests grant manager and approver to same person in A | Never let both conflicting assignments take effect |
| Expiration | Operate exactly at `expiresAt` | Denied; does not depend on cleanup schedule |
| Revocation and old token | Revoke assignment then reuse old token or cache | Blocked within committed revocation latency bound |
| Edit approved request | Change role or scope before applying | Old approval is not used |
| Retry apply | Resend apply command with same `requestId` | No duplicate assignment created |
| Inject sensitive field | User operator adds `adminRole` in profile update | Unauthorized field rejected; no privilege escalation |
| Lock administrator | User operator submits admin account to end-user suspend API | Denied by account type |
| Background task | Exporter loses permission after creating job but before downloading file | Result is not delivered against policy |
| Last admin | Two concurrent requests remove the last two admins | Tenant minimum invariant preserved |
| Permission source failure | Cannot verify assignment state for sensitive operation | Fail closed; never fall back to full privileges |

For list APIs, add tests with multi-tenant data and confirm no leaks via search results, total record counts, or pagination. For every state-changing endpoint, check the database, spawned tasks, and audit evidence; a denial HTTP status is insufficient if a background task was already enqueued beforehand.

A valuable test must explicitly specify principal, assignment set, timestamp, target resource, and policy version. Thus when it fails, developers can pinpoint whether the bug lies in the permission matrix, scope check, or permission lifecycle.

## 15. Capstone Implementation Sequence

Start with a thin slice: `SUPPORT_AGENT` with `user.read` and `session.revoke` on one tenant. Create test accounts belonging to two tenants, prove same-scope operations succeed and cross-tenant operations are blocked. Only then expand to user management, approval-gated grants, and data export.

Suggested execution order:

1. Write the action catalog and identify data and side effects of each action.
2. Finalize the role–permission matrix and object constraints; clarify which are everyday permissions and which need temporary grants.
3. Model assignments with tenant, expiration, revocation state, and grant source.
4. Implement backend checks against real resources, including internal call paths.
5. Add the request–approve–apply workflow with concurrency and retry controls.
6. Implement revocation, caching, logging, and background-task controls per chosen commitments.
7. Run the test suite for allowed permissions, denied permissions, expiration, and cross-tenant access.

To pass acceptance, learners must explain why a specific principal does or does not have permission to perform an action. The explanation must trace back from action through permission, assignment, scope, and constraints; answering "because that person is an admin" is insufficient.

The design meets its goal when roles reflect responsibilities, admin privileges have appropriate scope and expiration, all execution paths check the same policy, and permission changes are revocable and traceable. RBAC then becomes an operational permission lifecycle management mechanism, rather than just a role column in a users table.
