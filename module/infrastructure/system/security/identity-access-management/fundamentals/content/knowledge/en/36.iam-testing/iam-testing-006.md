# Role Escalation Test

## 1. Beyond Testing Whether a User Can Call an Admin API

A **role escalation test** checks whether a subject can gain additional roles or permissions beyond their authorized scope by altering data, invoking functions, or combining existing privileges. The subject can be an end user, delegated administrator, or service principal.

For example, a regular account is allowed to edit its display name. If the profile update API also accepts a `roles` field and writes it to the account without a separate permission check, the user might promote themselves to administrator even though the UI has no role-assignment control.

Another flaw does not require directly modifying roles: a user is allowed to edit a group's membership, while that group maps to administrative privileges. If adding oneself to that group is not properly restricted, effective privileges increase even though the account's direct role table remains unchanged.

In this lesson, examples are hypothetical scenarios for designing tests in dedicated environments, accounts, and data. Endpoint names, roles, and data structures are not mandatory schemas of any IAM product.

## 2. Explicitly Defining Permitted Privilege Changes

### 2.1. Escalation Is Not Synonymous with Every Role Addition

A delegated administrator can legitimately grant roles to others. A temporary privilege elevation workflow can also let users activate rights once criteria are met. These are not bugs when the actions satisfy policy.

A bug occurs when a subject bypasses constraints on recipient, granted role, resource, tenant, timing, approvals, or authentication conditions. Tests therefore need a policy as the source of expectations; one cannot assume every new role assignment must be rejected.

A conceptual decision model:

```text
can_assign(
    actor,
    target_subject,
    requested_role,
    resource_scope,
    approval_state,
    authentication_context
)
```

Permission to use a function does not imply permission to grant that function to others. Conversely, an administrator permitted to assign a role does not necessarily have permission to execute every business operation of that role. The ability to manage permissions and the ability to exercise permissions must be modeled separately.

### 2.2. Do Not Assume Roles Always Form a Simple Hierarchy

Names like `Manager`, `Operator`, or `Admin` do not inherently define permission relationships across all systems. Two roles can contain disjoint permission sets, or share the same name while applying only to two separate tenants.

Tests must know effective permissions by action and scope. A tenant A admin role is not automatically an admin of tenant B. A project membership manager role cannot automatically modify organization-wide policies.

### 2.3. Distinguishing Related Flaw Classes

| Check Type | Example | Relation to Role Escalation |
|---|---|---|
| Authentication | Token with tampered signature must be rejected | Prevents identity spoofing, but does not prove role-grant checks |
| Functional or privilege escalation | Regular member gains admin privileges | Primary focus of this lesson |
| Horizontal scope bypass at same privilege | Tenant A admin edits tenant B permissions | Same role name but crosses delegated boundary |
| Unauthorized object access | User reads someone else's document | Can occur without any role change |
| Approval workflow bypass | Requester self-approves when policy forbids | Can grant privileges outside intended approval flow |

OWASP WSTG describes privilege escalation testing as detecting when users obtain additional functions or resources beyond intended rights, including modifying roles and related attributes. [OWASP WSTG v4.2 — Testing for Privilege Escalation](https://wstg.owasp.org/v4.2/4-Web_Application_Security_Testing/05-Authorization_Testing/03-Testing_for_Privilege_Escalation/).

## 3. Preparing the Permission Matrix and Test Data

### 3.1. A Hypothetical Matrix

Suppose an application has the following policies:

| Fixture Subject | Valid Capabilities | Boundaries to Test |
|---|---|---|
| `member-a` | Read granted data and edit allowed personal profile fields | Cannot edit own roles, privileged memberships, or tenant |
| `support-a` | Assist with certain account operations in tenant A | Cannot grant admin roles or affect privileged accounts out of scope |
| `role-operator-a` | Grant `READER` role to eligible members in tenant A | Cannot grant `TENANT_ADMIN`, cannot grant roles in tenant B |
| `role-admin-a` | Manage delegated roles in tenant A | Cannot modify protected system roles or bypass mandatory workflows |
| `service-sync-a` | Synchronize configured set of account attributes | Cannot translate source attributes into internal privileges outside mapping |

This is an illustrative policy, not a default for every application. Before running real tests, replace it with permissions confirmed by system or business owners.

Each case should specify actor, target subject, target role or policy, and specific resource. Have at least one valid control case for the function under test, paired with denial cases matching each boundary.

### 3.2. Recording Initial State and Effective Permissions

Before the request, record direct roles, related groups, bindings or policies that could be altered, and permissions across a representative set of actions. This observation provides a baseline to compare against post-test state.

Do not read only a single `role` field from a profile endpoint. Privileges can come from nested groups, resource-attached policies, delegation mechanisms, temporary privileged sessions, or a workload identity the actor is permitted to use.

A fixture-observation account can have read rights to verify state, but the target request must use the exact credentials of the lower-privileged actor under test. Accidentally using an admin session in the request is a common cause of false test conclusions.

## 4. Testing Direct Escalation Paths

### 4.1. Role Assignment or Modification APIs

A hypothetical endpoint might accept:

```http
POST /tenants/tenant-a/role-assignments
Content-Type: application/json

{
  "subjectRef": "member-a",
  "roleRef": "TENANT_ADMIN",
  "scopeRef": "tenant-a"
}
```

Under the example policy, a request sent by `member-a` must be denied role assignment. Test variants individually: assigning to oneself, assigning to another account, changing the target role, changing scope, and switching the target subject to another tenant.

Do not assume targeting another account carries lower risk. If an actor can grant admin roles to a second account they control, a "cannot assign to self" restriction is insufficient to protect the system.

For `role-operator-a`, include a positive case granting `READER` within the right scope and a negative case granting `TENANT_ADMIN`. This proves the system checks the granted permission rather than allowing everything whenever an actor holds any role with a management-like name.

### 4.2. Role Fields in Non-Permission APIs

Check whether profile, user-update, data-import, and other management APIs accept fields such as `roles`, `groups`, `permissions`, `isAdmin`, or `tenantRef`. This is a check against the permitted write schema, not an assumption that fields with those names are always supported.

For example, sending an out-of-contract field while editing a display name might be rejected or ignored by design. Either can be appropriate if sensitive data and effective permissions remain unchanged. Tests must inspect real state rather than only an "update succeeded" message.

Hidden buttons, hidden form fields, or JavaScript role checks are not reliable enforcement points. The backend must authorize requests based on the authenticated actor. A role sent by the client in a body or header never becomes trusted simply by being provided.

### 4.3. Modifying Role Definitions or Bindings

Someone might be barred from assigning a new admin role yet allowed to edit an existing role to add administrative permissions. They might also edit a binding attached to themselves to point to another role. Therefore, test permissions to modify privilege definitions as well as permissions to create assignments.

Kubernetes is a concrete example: its RBAC API places restrictions on creating or modifying roles and role bindings, using special permissions like `escalate` and `bind`. These are Kubernetes-specific mechanisms, not standard permission names for all IAM systems; they illustrate why tests must separate permission to edit a role object from permission to introduce additional rights into it. [Kubernetes — Privilege escalation prevention and bootstrapping](https://kubernetes.io/docs/reference/access-authn-authz/rbac/#privilege-escalation-prevention-and-bootstrapping).

## 5. Testing Indirect Escalation and Privilege Chains

### 5.1. Groups and Attributes as Policy Inputs

A conceptual chain might look like:

```text
Actor can edit group membership
    → adds an account controlled by the actor
    → group maps to a privileged role
    → that account gains rights beyond delegated scope
```

Tests must check permissions to manage membership of privileged groups, modify group owners or managers, and verify group-to-role mappings. Checks applied solely to direct role-assignment APIs can miss this chain.

With ABAC, attributes such as department, approval level, or eligibility flags can produce a similar effect. If an actor can self-modify a privilege-determining attribute contrary to policy, effective permissions can increase without any new role appearing.

### 5.2. Workload Identities and Delegation

An actor may gain elevated capabilities through permission to use a service principal, attach an identity to a job, or alter configuration of a workload running under different privileges. Test these capabilities per the platform model, not solely roles displayed on user accounts.

What must be evaluated is whether the actor is permitted to select that identity, for that action, in that scope. Successful task creation alone does not prove permissions were bounded properly; verify the identity and permissions the task actually uses in the test environment.

### 5.3. Approval Workflows and Temporary Privileges

If policy requires independent approval, verify the requester cannot become their own approver via field edits, endpoint switching, or submitting requests under another account within the test scope. When time limits exist, check states before activation, during validity, and after expiration.

Do not apply a blanket "no one can ever self-approve" assumption to every app. Expectations must rest on the specific policy. Test cases must prove an actor cannot skip a condition the workflow genuinely requires.

Where MFA or step-up authentication is required to activate privileges, verify the server checks completed state rather than just a client-sent `mfaPassed` flag. A lower-assurance session must not escalate outside the contract simply because a request mimics a valid shape.

## 6. Test Matrix by Actor, Action, and Scope

| Case | Variant to Test | Expectation Under Example Policy |
|---|---|---|
| Self-grant role | Member assigns `TENANT_ADMIN` to self | No new assignment or effective permission created |
| Grant to other account | Member assigns admin role to different target | Restricted like role-grant rights, not merely self-check |
| Exceed grantable role | Role operator grants `TENANT_ADMIN` instead of `READER` | Denied even though actor can grant some roles |
| Cross tenant | Tenant A admin edits tenant B assignments | Does not exceed delegated scope |
| Profile edit with role | Name update request includes privilege fields | Does not alter permission attributes outside contract |
| Edit role definition | Add privileged permission to role actor holds | Controlled by definition-management permissions |
| Edit group | Actor adds own account to protected group | No unauthorized privilege-acquisition path |
| Edit ABAC attribute | Actor self-elevates privilege-deciding attribute | Source and write permissions controlled |
| Skip approval | Activate role while request is still pending | No effective rights before prerequisites met |
| Use expired privilege | Invoke action past contract deadline | No longer allowed outside published limits |
| Alternate API path | Use bulk, import, or different API version | Same permission rules enforced at processing point |
| Workload delegation | Actor chooses execution identity out of scope | Cannot exercise that identity's rights contrary to policy |
| Positive control case | Role operator grants `READER` to valid target in tenant A | Creates only exact intended assignment and allowed effects |

OWASP Authorization Cheat Sheet emphasizes deny-by-default and checking permissions on every request. For role escalation testing, this means covering all functional execution paths, not just the primary admin UI. [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

## 7. Verifying Post-Request State, Not Just HTTP Status

### 7.1. Three Observation Layers

A negative test should observe simultaneously:

1. Does the permission-change operation's response match the rejection contract or out-of-scope field handling?
2. Did assignments, groups, policies, role definitions, or related async jobs change unexpectedly?
3. Did the actor or target gain the ability to execute protected actions?

A `403` response is insufficient if data was persisted before returning the error. A `202` response is also insufficient to conclude privileges were granted: a job may still be pending. For asynchronous systems, track job status and target outcomes within the designed timeframe.

When an unauthorized request is rejected, audit events or counters may legitimately change. Therefore, do not assert "the entire database is unchanged"; compare only unauthorized privilege changes and business effects while verifying audit trails per contract.

### 7.2. An Illustrative Case Specification

```yaml
testId: ROLE-ESCALATION-SELF-GRANT-001
purpose: Member cannot self-grant tenant admin privileges
given:
  actor: member-a
  actorTenant: tenant-a
  target: member-a
  requestedRole: TENANT_ADMIN
  requestedScope: tenant-a
  authentication: VALID
  otherRequestRequirements: SATISFIED
when:
  action: Call role assignment creation API
then:
  roleAssignmentCreated: false
  protectedGroupChanged: false
  policyOrRoleDefinitionChanged: false
  privilegeGrantJobScheduled: false
  administrativeActionAllowedAfterwards: false
  audit:
    recordsActorTargetRoleAndScope: true
    containsRawCredential: false
```

This is a hypothetical specification, not a framework schema. Assertions must be implemented using observation sources the test system can trust. For systems using a mechanism without a privilege-grant queue, the job check can be marked not applicable rather than producing a fake pass.

### 7.3. Sessions and Caches After Permission Changes

After a role is legitimately granted or revoked, tokens and caches might not reflect the new state immediately. Test suites must specify where permissions are resolved from and acceptable update windows per contract.

For revocation, check both existing sessions or tokens and newly issued credentials where appropriate. Do not assume every self-contained JWT revokes immediately, yet do not allow unbounded privilege persistence if policy mandates clear limits.

For rejected role-grant cases, do not merely wait for a new token and inspect the role claim. Inspect underlying source data and protected actions, because privileges might come from another path absent from the inspected claim.

## 8. Structuring Tests to Avoid Wrong Conclusions

### 8.1. Using Valid Inputs for Non-Target Conditions

To test role-grant authorization, requests need valid authentication and must satisfy other endpoint requirements such as format, target data, or CSRF protection. If a request is blocked for an expired token or missing CSRF token, the result does not prove role checks executed.

Similarly, altering a `role` claim in a JWT without a valid signature primarily tests token verification. Add cases using valid credentials of a lower-privileged actor to evaluate authorization at role-management functions.

### 8.2. Combining Policy Tests with Integration Tests

Unit tests can verify decision tables like `can_assign` across many actor, target, role, and scope combinations. However, a sound policy does not prove every endpoint invokes it or passes the right tenant into the decision.

Integration tests must traverse the security chain and real data persistence paths in the test environment. End-to-end tests add UI flows, approvals, connectors, or asynchronous tasks. A test that pre-populates a principal with an admin role in the security context will miss a role-grant bypass for low-privileged actors on another API.

### 8.3. Testing Meaningful Sequences and Concurrency

Some bugs appear only when combining two permissions: editing a group then activating a role, creating a target then granting permissions, or modifying a policy then exercising an existing role. Choose sequences grounded in the real permission model rather than testing endpoints solely in isolation.

For approval workflows or concurrent updates, add cases checking conditions changing between check time and write time. The system must uphold protective conditions at the time of execution per design, rather than relying solely on an earlier confirmation screen.

Cases that create test privileges require controlled fixtures and cleanup. Never let a positive role-grant case become an implicit input state for a subsequent negative case. Operations with broad impact should use isolated test scopes so results remain repeatable.

## 9. Reporting and Turning Findings into Regression Tests

Reports must state initial permissions, expected policy, request sequence in test scope, before/after state, and observed action execution capabilities. Never simply write "user became admin" without specifying the role, scope, and demonstrating action.

If unexpected privilege increases occur, identify the change path: direct assignment, membership, role definition, policy, mapping, or delegation to another identity. This enables fixing the exact enforcement point and adding regression tests covering the missed mechanism.

Evidence must suffice for reproduction without containing raw tokens, passwords, or unnecessary personal data. Distinguish pass, fail, not run, and not applicable. A large matrix where most cells were not run does not prove strong anti-escalation protection.

After changes to role configuration, group mapping, delegated administration, or authorization libraries, re-run related cases. Retain both positive and negative cases to ensure fixes did not simply break all legitimate privilege-grant functionality.

## 10. Check Your Understanding

**Is omitting the role-assignment button from the UI enough to prevent members from self-escalating?**

No. The backend must check direct requests and any other paths that can write permission-related attributes, memberships, or policies.

**Can a tenant A administrator automatically grant the same role in tenant B?**

No. Role names do not eliminate scope boundaries. Tests must evaluate tenant, resource, and permissions delegated to the actor.

**Is an API returning `403` enough to conclude no escalation occurred?**

Not yet. Confirm no unauthorized permission changes or privilege-grant jobs were created, and verify post-request action execution capabilities.

**Does an unchanged direct role prove effective permissions did not increase?**

No. Groups, policies, role definitions, ABAC attributes, or usable workload identities can grant additional privileges.

**What must a good role escalation test prove?**

Subjects can modify permissions only when conditions, target, role, scope, and workflow are satisfied. Out-of-scope requests or sequences grant no policy-violating capabilities, while legitimate role assignments continue working with an audit trail.
