# Testing Effective Access Across Multiple Roles and Denied Cases

> **Chapter: Authorization.** In **DEVOPS_BACKSTAGE**, a user may be a developer, a service owner, a Platform team member, or an auditor; backend plugins can also call APIs using a service identity. To protect Catalog, Software Templates, TechDocs, and DevOps operations, effective access must be tested across every **principal – role – action – resource** combination. This lesson builds a test matrix, verifies both allowed and denied outcomes, and inspects boundaries where permissions may be misapplied.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain how effective access is determined by principal, permission, resource, conditions, and policy.
2. Distinguish organizational convention roles from permissions that Backstage/plugins actually check.
3. Build a role–action–resource matrix for developer, owner, platform admin, auditor, and service principal.
4. Test `ALLOW`, `DENY`, and `CONDITIONAL` decisions.
5. Write unit tests for policy logic and integration tests for the permission framework/plugin endpoints.
6. Test valid, unauthorized, invalid-identity, and unmet resource-condition cases.
7. Verify backend APIs enforce permissions even when users call them directly instead of through the UI.
8. Distinguish `401 Unauthorized`, `403 Forbidden`, and system errors in test results.
9. Maintain regression tests when changing Group memberships, role mappings, permission policies, or plugins.

## 2. What Does “Effective Access” Mean?

A user signing in successfully is not necessarily permitted to perform every action. Effective access is the outcome when the system evaluates a specific request against the identity, permission, resource, and active policy.

It can be modeled as:

```text
Effective access =
  Principal
  + Permission / Action
  + Resource
  + Context / Conditions
  + Policy decision
```

For example:

- Principal: `user:default/alex`.
- Group/role: member of `group:default/payments-team`, role Service Owner.
- Permission: update Component metadata.
- Resource: `component:default/payments-service`.
- Context: the Component's owner is `group:default/payments-team`.
- Result: `ALLOW` if the policy permits owners to update that type of change.

If the same user sends a request to update `component:default/customer-portal`, the result can be `DENY` because the Component belongs to another team. A role does not automatically grant global privileges; access depends on the resource and action.

### 2.1 Authentication, Identity, Role, and Authorization

| Concept | Question | Example |
|---|---|---|
| Authentication | Has the caller been authenticated? | Signed in via OIDC |
| Identity | Who is the caller? | `user:default/alex` |
| Group membership | Which groups does the user belong to? | `group:default/payments-team` |
| Role | Which responsibilities does the organization assign? | Developer, Service Owner, Auditor |
| Permission | Which action is being queried? | `catalog.entity.read` |
| Authorization | Is this subject allowed to perform the action on this resource? | `ALLOW`/`DENY`/`CONDITIONAL` |

Backstage Permission Framework provides the mechanism for plugins to check permissions. How roles are structured can be handled by a custom policy, Group memberships, or an additional RBAC plugin. The names Developer, Service Owner, Platform Admin, and Auditor in this lesson are **illustrative organizational roles**, not a built-in default role list automatically created in every Backstage instance.

## 3. Permission Framework and Three Decision Types

### 3.1 Permissions Declared by Plugins

Plugins define the permissions their APIs need to check. For instance, Catalog has permissions related to reading, creating, and deleting entities or locations; Scaffolder has permissions for creating/reading/canceling tasks and accessing templates/steps depending on version.

A permission typically has:

- An identifier name, e.g., `catalog.entity.read`.
- A permission kind: resource permission or a permission not attached to a specific resource.
- A resource type when the permission needs entity-level condition checks.
- Metadata and rules supporting policy/permission integration.

Specific permission names depend on the plugin and version. Read the permission list published by the installed plugin; never guess names from UI button labels.

### 3.2 Permission Policy Decides

The policy receives a permission request along with principal information and returns one of these outcomes:

| Result | Meaning | Expected behavior |
|---|---|---|
| `ALLOW` | Request is permitted | Plugin continues processing |
| `DENY` | Request is not permitted | Plugin rejects |
| `CONDITIONAL` | Additional conditions must be evaluated on resources | Resource permission integration applies conditions before returning data |

`CONDITIONAL` is not a broad form of `ALLOW`. For example, a policy might allow reading entities owned by the user's team; Catalog must apply the condition to each entity so only matching entities are returned.

If a plugin does not properly support resource permissions/conditional decisions, do not assume conditions will enforce themselves. Check the plugin's integration capabilities and test results on real resources.

### 3.3 Access Check Flow

```mermaid
flowchart TD
  REQ["HTTP request / plugin call"] --> AUTH["Verify credentials"]
  AUTH --> ID["Identify principal and identity"]
  ID --> PERM["Plugin requests permission"]
  PERM --> POLICY["Permission policy"]
  POLICY --> DEC{"Decision"}
  DEC -->|"ALLOW"| EXEC["Plugin processes request"]
  DEC -->|"DENY"| FORBID["Reject request"]
  DEC -->|"CONDITIONAL"| COND["Apply condition on resource"]
  COND --> FILTER["Process only matching resources"]
  COND --> FORBID
```

A test that merely invokes the policy function is not enough to prove an endpoint actually protects data. Verify that the plugin calls the permission service, handles conditional decisions, and rejects unauthorized requests on the backend.

## 4. Building a Role Model for DEVOPS_BACKSTAGE

Before writing tests, agree on what each role is allowed to do. The table below is a sample model; organizations must map it to Groups, RBAC roles, or custom policies in deployment.

| Sample role | Purpose | Typical permissions |
|---|---|---|
| Developer | Develop and discover software | Read Catalog, view Docs, create allowed Scaffolder tasks |
| Service Owner | Responsible for one or more entities | Developer permissions plus updating metadata/operations on entities within scope |
| Platform Admin | Administer portal and platform | Manage config/catalog locations/templates per policy; sensitive actions require audit |
| Auditor | Inspect and collect evidence | Read permitted data, view audits; cannot edit or deploy |
| Service Principal | Plugin/backend performing work | Call only API-to-API endpoints permitted by policy |
| Anonymous/Unauthenticated | Lacks valid identity | Access only configured public endpoints; deny private data |

A role can map to a Group:

- `group:default/developers`
- `group:default/payments-team`
- `group:default/platform-admins`
- `group:default/auditors`

Group membership must come from an authoritative identity source or established governance process. Never create roles by trusting a role string sent directly by the frontend.

### 4.1 Sample Action Matrix

| Resource / action | Developer | Resource owner | Platform Admin | Auditor | Service |
|---|---:|---:|---:|---:|---:|
| Read internal Catalog entity | ALLOW | ALLOW | ALLOW | ALLOW | Per API scope |
| Update entity metadata | DENY | ALLOW within scope | ALLOW per policy | DENY | Dedicated APIs only |
| Delete entity/location | DENY | Usually DENY | Controlled ALLOW | DENY | DENY by default |
| View permitted TechDocs | ALLOW | ALLOW | ALLOW | ALLOW | Per API scope |
| Create approved Scaffolder task | ALLOW | ALLOW | ALLOW | DENY | Per automation scope |
| Cancel someone else's task | DENY | DENY by default | Per policy/audit | DENY | Only service-managed tasks |
| Deploy dev/staging service within scope | Per policy | ALLOW within scope | ALLOW per policy | DENY | Per workload scope |
| Deploy production | DENY by default | Requires separate approval/policy | Requires separate approval/policy | DENY | Authorized pipelines only |

You do not have to adopt this exact sample table. Explicitly define exceptions, especially for delete, publish, location changes, and production deployments. Admin privileges also need scoping by duty and audit logging.

### 4.2 Roles Do Not Replace Resource Ownership

If Alex is a member of `payments-team`, that can grant Alex access to `payments-service` when the policy evaluates Group ownership. It does not mean Alex owns all Components or can deploy to every environment.

Test separately:

- User belongs to the exact owner Group.
- User belongs to a different Group.
- User belongs to multiple Groups.
- User has no Group membership.
- Group exists but membership data has not synced yet.
- Owner Group changes or no longer exists.

## 5. Designing a Test Matrix Before Running

A solid matrix covers at least four dimensions:

1. **Principal:** user, service, anonymous, or invalid identity.
2. **Role:** developer, owner, admin, auditor, and unrelated groups.
3. **Action:** read, create, update, delete, deploy, approve.
4. **Resource/context:** own team's entity, another team's entity, public/private, dev/staging/production.

Sample test cases:

| ID | Principal / role | Action | Resource | Expected outcome |
|---|---|---|---|---|
| P01 | Developer / developers | Read | `payments-service` | ALLOW |
| P02 | Developer / developers | Update | `payments-service` | DENY |
| P03 | Owner / `payments-team` | Update | `payments-service` | ALLOW |
| P04 | Owner / `payments-team` | Update | `customer-portal` | DENY |
| P05 | Platform Admin | Delete | Test location | ALLOW per policy and audit |
| P06 | Auditor | Read | Audited entity | ALLOW |
| P07 | Auditor | Update | Any entity | DENY |
| P08 | Anonymous | Read | Internal entity | DENY |
| P09 | Service `delivery` | Read | Scoped Catalog API | Per service policy |
| P10 | Service `delivery` | Delete | Catalog entity | DENY by default |
| P11 | User without Group | Deploy | Production service | DENY |
| P12 | Owner | Deploy | Service's dev environment | ALLOW if policy permits |
| P13 | Owner | Deploy | Production | DENY if lacking approval |
| P14 | Disabled/unresolved user | Update | Entity | DENY |
| P15 | Developer | Read | Condition-restricted entity | Return only resources satisfying condition |

Do not just count tests. Each critical permission needs at least one allowed case and one denied case, plus key boundaries such as a different resource owner, different namespace, and different principal type.

## 6. Preparing Stable Test Data

Use explicit fixtures so tests are repeatable. For example:

| Fixture | Identity / ownership | Purpose |
|---|---|---|
| `user:default/alex` | Member of `group:default/payments-team` | Developer/Owner |
| `user:default/sam` | Member of `group:default/customer-team` | Other team's user |
| `user:default/pat` | Member of `group:default/platform-admins` | Platform Admin |
| `user:default/lee` | Member of `group:default/auditors` | Auditor |
| `user:default/guest` | No privileged Groups | Regular user |
| Service `delivery` | Service principal for Delivery plugin | API-to-API |
| Anonymous | No valid credentials | Test public access |

Entity fixtures:

- `component:default/payments-service`, owner `group:default/payments-team`.
- `component:default/customer-portal`, owner `group:default/customer-team`.
- `component:default/internal-tool`, internal visibility or dedicated condition.
- One allowed Scaffolder template and one restricted template.
- One dev deployment resource and one production resource.

Never use production data or real tokens in tests. Fixtures should have stable names and be reset between runs to avoid order dependencies.

## 7. Unit Testing Policy Logic

### 7.1 Extracting Business Rules into Testable Functions

Example simple policy for Component operations. The code below illustrates sample organizational rules, not Backstage's default policy:

```ts
type Role =
  | 'developer'
  | 'service-owner'
  | 'platform-admin'
  | 'auditor';

type Action = 'read' | 'update' | 'delete' | 'deploy';

type Principal = {
  kind: 'user' | 'service' | 'anonymous';
  roles: Role[];
  ownershipEntityRefs: string[];
};

type Resource = {
  owner: string;
  environment?: 'dev' | 'staging' | 'production';
};

function canPerform(
  principal: Principal,
  action: Action,
  resource: Resource,
): boolean {
  if (principal.kind !== 'user') {
    return false;
  }

  const isAdmin = principal.roles.includes('platform-admin');
  const isOwner = principal.ownershipEntityRefs.includes(resource.owner);

  if (action === 'read') {
    return true;
  }

  if (action === 'update') {
    return isAdmin || isOwner;
  }

  if (action === 'delete') {
    return isAdmin;
  }

  if (action === 'deploy') {
    return (
      (isAdmin || isOwner) &&
      resource.environment !== 'production'
    );
  }

  return false;
}
```

The sample function expresses several decisions:

- Only user principals are evaluated in this rule; services need separate policies.
- Users can read internal entities in this example.
- Owners can only update entities whose owner ref is in their ownership refs.
- Delete is restricted to Platform Admins.
- Production deploy requires separate approval/policy, so this rule denies it.

If the application uses the RBAC plugin, roles can be resolved from role assignments instead of stored directly in a `roles` field. If the policy relies on Group ownership, fixtures must accurately reflect ownership refs supplied by the identity/user info service.

### 7.2 Table-Driven Tests

Example with Jest:

```ts
import { describe, expect, it } from '@jest/globals';

const payments = {
  owner: 'group:default/payments-team',
  environment: 'dev' as const,
};

type Case = {
  name: string;
  principal: Principal;
  action: Action;
  resource?: Resource;
  expected: boolean;
};

const cases: Case[] = [
  {
    name: 'owner can update owned component',
    principal: {
      kind: 'user',
      roles: ['service-owner'],
      ownershipEntityRefs: ['group:default/payments-team'],
    },
    action: 'update',
    expected: true,
  },
  {
    name: 'developer cannot update component',
    principal: {
      kind: 'user',
      roles: ['developer'],
      ownershipEntityRefs: ['group:default/payments-team'],
    },
    action: 'update',
    expected: false,
  },
  {
    name: 'owner cannot update another team component',
    principal: {
      kind: 'user',
      roles: ['service-owner'],
      ownershipEntityRefs: ['group:default/payments-team'],
    },
    action: 'update',
    resource: { owner: 'group:default/customer-team' },
    expected: false,
  },
  {
    name: 'auditor cannot delete',
    principal: {
      kind: 'user',
      roles: ['auditor'],
      ownershipEntityRefs: [],
    },
    action: 'delete',
    expected: false,
  },
  {
    name: 'service principal cannot use user-only update rule',
    principal: {
      kind: 'service',
      roles: [],
      ownershipEntityRefs: [],
    },
    action: 'update',
    expected: false,
  },
];

describe('effective access rules', () => {
  it.each(cases)('$name', testCase => {
    const resource = testCase.resource ?? payments;

    expect(
      canPerform(
        testCase.principal,
        testCase.action,
        resource,
      ),
    ).toBe(testCase.expected);
  });
});
```

This example focuses on a rule function for fast testing of combinations. In real code, define shared fixture types and add cases for combined roles, multiple Groups, production environments, ownerless resources, and unknown principals.

### 7.3 Key Unit Test Cases

- Developer cannot update/delete merely because they have read permission.
- Owner can act only on entities they own.
- Group A's owner cannot act on Group B's entities.
- Auditor cannot modify data.
- Admin has administrative rights strictly within scope, not automatically bypassing all policies.
- Service principal cannot use user-only rules.
- Anonymous and unresolved identities are both denied for internal resources.
- Production deployments are denied if approval context is missing.
- Resources without an owner are not opened via overly broad fallbacks.

## 8. Testing `PermissionPolicy` and Conditional Decisions

Unit testing business rule functions does not prove the policy is wired properly into the Backstage Permission Framework. Verify that the adapter/policy receives the right permission, principal, and resource context.

### 8.1 Testing Policy Decisions

With the Permission Framework, the policy receives a permission request and user context, then returns a `PolicyDecision`. Tests should verify:

- Exact permission names are recognized.
- User principals map to the right identity and ownership refs.
- Service principals are distinguished from users.
- Unsupported permissions receive `DENY`.
- Exception branches or identity errors do not cause the policy to accidentally `ALLOW`.
- Each policy branch returns the expected `ALLOW`, `DENY`, or `CONDITIONAL`.

You can invoke `PermissionPolicy.handle(...)` directly in unit tests using `PolicyQuery` and `PolicyQueryUser` fixtures matching your installed version's types. Import types and helpers from the corresponding permission packages; avoid hand-crafting schema-mismatched objects or mocks that omit fields the policy actually reads.

### 8.2 Testing Conditional Permissions

Example policy allowing entity reads if the user belongs to the owner Group:

| Principal | Entity owner | Condition | Result on resource |
|---|---|---|---|
| Alex in `payments-team` | `payments-team` | Owner match | ALLOW |
| Alex in `payments-team` | `customer-team` | Owner mismatch | DENY / filtered out |
| Auditor | Auditable entity | Audit scope match | ALLOW |
| Guest | Restricted internal entity | Condition not satisfied | DENY / filtered out |

Conditional tests must pass through the plugin's resource permission integration. If you only assert that the policy returns `CONDITIONAL`, you have only verified that the policy builds conditions; you have not verified that Catalog or the target plugin actually applies conditions to entities.

### 8.3 Checking Resource Permissions on Real Data

Use fixtures with multiple entity owners and invoke the endpoint/plugin permission flow. Verify:

- Entities belonging to permitted Groups can be read.
- Entities belonging to other Groups do not appear in results.
- Query filters/pagination do not leak restricted entities.
- Resources missing owner metadata are handled according to an explicit rule.
- Because conditions are enforced on the backend, direct API calls still cannot bypass the filter.

Conditional authorization is particularly important for list-returning APIs: test both individual entities and result sets, as a list response can accidentally include out-of-scope resources.

## 9. Integration Testing: Verifying Plugins Enforce Permissions

Integration tests must send requests through the actual deployed components: auth, permission policy, plugin routes, and resource resolvers.

### 9.1 What to Verify

1. Valid user credentials are recognized properly.
2. Group memberships and ownership refs resolve per fixtures.
3. The permission client/plugin requests the right permission.
4. The policy is invoked and its decision applied.
5. Routes reject requests when the policy returns `DENY`.
6. Conditional permissions are enforced on resources.
7. Responses contain no out-of-scope data.
8. Logs/audits record principal, action, resource, and outcome without leaking tokens.

If the test harness supports spinning up a backend with mock services, replace auth/identity/permission dependencies with deterministic fixtures. When verifying real wiring, run backend tests with the actual permission policy and plugin modules rather than mocking the very permission service under test.

### 9.2 Testing APIs Directly

Do not test only UI buttons. Call APIs directly using credentials from each fixture:

- Request with valid, permitted user credentials.
- Request with valid user credentials lacking permission.
- Request with service credentials to a user-only endpoint.
- Request without credentials.
- Request with invalid/expired token.
- Request referencing a resource from another team or namespace.

An endpoint might hide the Update button from Developers, yet if the backend omits permission checks, a Developer can still send direct HTTP requests. This is an authorization bug that integration tests must catch.

## 10. Negative Testing: Cases That Must Be Denied

Testing `DENY` must be a mandatory part of the test suite, not a few extra checks added after `ALLOW` passes.

### 10.1 Denial Matrix

| Case | Example | Expected outcome |
|---|---|---|
| Unauthenticated | No credentials sent | `401` or auth challenge per configuration |
| Invalid/expired token | Invalid bearer token | `401` |
| Valid user lacking permission | Developer calls delete entity | `403` |
| Wrong ownership | Payments owner updates Customer entity | `403` |
| Wrong Group membership | User left Group and identity data updated | `DENY` |
| Wrong principal kind | Service calls user-only route | Denied |
| Undefined/unsupported permission | Request to an action with no policy | `DENY` |
| Unmet condition | Entity belongs to another team | `DENY` or absent from results |
| Non-existent resource | Update non-existent entity ref | `404` or API-appropriate result; must not grant fake permission |
| Forged input | Frontend sends arbitrary owner/role | Ignore or reject untrusted fields |
| Missing approval | Owner deploys production without approval | `DENY` |
| Policy dependency error | Cannot fetch identity/role | Fail closed for protected resources |

Specific HTTP status codes depend on middleware and API contracts. Typically `401 Unauthorized` indicates missing or invalid credentials; `403 Forbidden` indicates the caller is authenticated but unauthorized. Some APIs may return `404` to avoid disclosing resource existence. Check the exact contract and do not assume every denial is `403`.

### 10.2 Fail Closed

When principal, Group membership, resource owner, or conditions cannot be determined, policies for private resources should deny under the fail-closed principle.

Example situations:

- Identity provider temporarily fails to return membership.
- User entity does not exist in Catalog.
- Permission policy does not recognize the permission.
- Resource resolver fails to fetch the entity.
- Condition evaluation fails.
- Owner data is missing or malformed.

Never use an “allow on error” fallback just to keep the UI working. If business continuity requires access during an upstream outage, design a degraded mode with narrow scope, time limits, and explicit auditing.

## 11. Testing Role Changes Over Time

Effective access does not depend solely on policy code. It also depends on identity data and organizational changes.

Regression scenarios:

1. Alex is added to `payments-team`; verify owner permissions take effect after identity/catalog sync.
2. Alex is removed from `payments-team`; verify related permissions are revoked within sync and policy cache windows.
3. A service changes owner from `platform-team` to `payments-team`; permissions for old and new teams are re-evaluated.
4. A user simultaneously belongs to `developers` and `auditors`; clearly verify combined access and deny precedence.
5. An admin has their role removed; verify admin access disappears after cache/identity refresh.
6. A Group changes namespace or entity ref; check permission rules referencing that Group.
7. A service principal is rotated or changes plugin identity; verify service-to-service allowlists do not broaden unintentionally.

Define acceptable revocation latency. If Group membership caches or identity syncs run periodically, test the interval between source change and new access taking effect.

## 12. Distinguishing UI Tests and Security Tests

| Test type | What it can prove | What it cannot prove alone |
|---|---|---|
| UI/component test | Buttons/routes render according to permission API | Whether the real backend rejects unauthorized requests |
| Policy unit test | Rules return the right decision for given inputs | Whether plugin routes actually call the permission service |
| Permission integration test | Policy, permission client, and plugin work together | Whether all external systems enforce matching privileges |
| API negative test | Backend rejects direct requests | Whether the UI displays the right state |
| End-to-end test | User flows across portal and backend | All role/resource combinations without a matrix |

The UI can use the permission API to hide buttons or show notices. That improves UX; the security boundary remains backend endpoints and target systems.

## 13. Auditing and Test Evidence

A solid test suite should leave enough evidence for reviewers to understand who can do what and why.

Logs/audits should capture necessary fields:

- Request/correlation ID.
- Principal type and principal ref (if available).
- Requested permission/action.
- Resource/entity ref or redacted identifier per policy.
- Decision: `ALLOW`, `DENY`, or `CONDITIONAL`.
- Relevant policy reason/code without sensitive data.
- Timestamp and executing plugin/endpoint.

Never log bearer tokens, cookies, API keys, or payloads containing secrets. Minimize PII; log only user/entity identifiers necessary for auditing under retention policies.

Test reports can summarize:

| Metric | Meaning |
|---|---|
| Permission coverage | Percentage of critical permissions with tests |
| Role/action coverage | Percentage of role–action combinations tested |
| Negative case coverage | Percentage of denial cases verified |
| Conditional coverage | Percentage of conditions tested both satisfied and unsatisfied |
| Endpoint enforcement | Percentage of sensitive endpoints tested with direct calls |
| Revocation coverage | Access revocation scenarios tested |

Do not rely on a single coverage figure to conclude safety. A permission with 100% line coverage that lacks a test for another team's owner can still harbor an authorization bug.

## 14. Hands-On Exercise: Testing Catalog and Deployment Permissions

### Context

The portal has four user groups: Developers, Payments Team, Platform Admins, and Auditors. The Catalog contains `payments-service` and `customer-portal`. The Delivery plugin provides dev/staging/production deployment actions.

### Part A — Prepare Roles and Resources

1. Create user fixtures for each role and one service principal.
2. Create explicit Group memberships.
3. Create two Components with different owners.
4. Create deployment resources in `dev`, `staging`, and `production`.
5. Identify the permissions/actions that Catalog and the Delivery plugin actually publish.
6. Document the active policy and conditions.

### Part B — Test Allowed Permissions

1. Developer reads an authorized Catalog entity.
2. Payments Owner updates metadata of `payments-service`.
3. Auditor reads data within audit scope.
4. Platform Admin performs an audited sandbox administrative operation.
5. Owner deploys `payments-service` to `dev` if permitted by policy.
6. Service principal calls a scoped internal endpoint.

### Part C — Test Denied Cases

1. Developer tries to update and delete `payments-service`.
2. Payments Owner tries to update `customer-portal`.
3. Auditor tries to create a Scaffolder task or deploy.
4. Service principal tries to call a user-only endpoint.
5. Anonymous calls an internal entity API.
6. Owner tries to deploy to production without approval.
7. Send direct requests to the backend even though the UI hides the button.
8. Forge Group/role in the request body and verify the backend ignores that data.

### Part D — Test Identity Changes

1. Remove Alex from `payments-team` in fixtures.
2. Re-run the `payments-service` update request.
3. Verify permission is revoked once identity data updates.
4. Transfer the Component's owner to `customer-team`.
5. Test both the old owner and the new owner.
6. Record any sync/caching delay if present.

### Completion Criteria

- A clear principal–role–action–resource matrix exists.
- Each critical permission has both `ALLOW` and `DENY` tests.
- Conditional decisions are tested against real resources.
- Sensitive endpoints are called directly by unauthorized principals.
- Service principals are not mistakenly evaluated under user-only rules.
- Role/group changes have regression tests and revocation latency is defined.
- Test evidence includes request ID, principal, action, resource, and decision.
- No tokens or secrets appear in fixtures/logs.

### Self-Check Questions

1. Why does a successful sign-in not prove a request is permitted?
2. How do roles and permissions differ?
3. When does a permission return `CONDITIONAL`?
4. Why test an owner against another team's entity?
5. Why is hiding a Delete button in the UI insufficient to prove backend security?
6. What is the difference between `401` and `403` in negative tests?
7. Why do service principals require a dedicated test matrix?
8. When Group membership changes, why test revocation latency?
9. If the policy cannot resolve a resource owner, how should it behave?
10. How do you verify conditions are applied across an entire list result?

## 15. References

- [Backstage — Permission Framework](https://backstage.io/docs/permissions/overview/)
- [Backstage — Permission Concepts](https://backstage.io/docs/permissions/concepts/)
- [Backstage — Writing a Permission Policy](https://backstage.io/docs/permissions/writing-a-policy/)
- [Backstage — Permission Integration](https://backstage.io/docs/permissions/plugin-authors/05-adding-a-new-resource-type/)
- [Backstage — Conditional Permissions](https://backstage.io/docs/permissions/plugin-authors/06-conditional-permissions/)
- [Backstage — Testing Permission Policies](https://backstage.io/docs/permissions/writing-a-policy/)

> **Version note:** Permission names, policy types, resource rules, and test utilities depend on your Backstage version and installed plugins. Roles in this lesson are design examples for `DEVOPS_BACKSTAGE`; map them to your actual Group/RBAC/custom policies. This lesson focuses on designing and testing effective access; a formal domain Content QA pass has not yet been performed.
