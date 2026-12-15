# Designing Roles, Groups, and Least-Privilege Checks

In a Keycloak-backed system, a successful login does not mean a user may perform every action. Permissions must be designed from business needs, distributed via roles and groups, emitted into tokens according to client scope, and enforced wherever data is accessed.

This hands-on lab builds an authorization model for an expense approval system. You will create roles and groups, inspect effective permissions, run a framework-independent policy test suite, and prove that unauthorized cases are denied. The concepts apply to web systems and APIs broadly and do not depend on Java or Spring Security.

## 1. Problem Statement and Outputs

The system has two tenants, `tenant-a` and `tenant-b`. Employees create expense requests and read their own requests. Reviewers read requests within their assigned tenant and approve within a limit. Auditors view restricted audit logs. Export capability is granted separately when needed.

Mandatory constraints:

- Users cannot read another tenant's data merely by knowing an object ID.
- A reviewer may not approve their own expense request.
- Read permission does not imply approve or export permission.
- Users without business roles can still authenticate, but cannot perform business actions.
- Any missing or unrecognized authorization condition must result in denial.
- Business accounts must not hold Keycloak administrative privileges.

Required outputs include an action-to-role matrix, group hierarchy, test accounts, token evaluation results, and an authorization test suite. Do not start by creating a single `admin` role and carving out exceptions later.

## 2. Identifying Where Permission Decisions Happen

```mermaid
flowchart LR
    A[Users and groups in Keycloak] --> B[Effective roles]
    B --> C[Client role scopes and mappers]
    C --> D[Access token]
    D --> E[API verifies token]
    E --> F[API-specific roles]
    G[Trusted data: tenant, owner, status, limit] --> H[Business policy]
    F --> H
    H --> I[Allow or deny]
```

Keycloak manages identities and distributes permission claims. In this design, the API is responsible for deciding access to specific resources. Creating a role in Keycloak does not automatically protect an endpoint; developers must wire that role into API policy.

The target formula is:

```text
Action allowed
  = token verified and accepted for the API
    AND internal identity is active
    AND holds required business role
    AND matches tenant
    AND satisfies object and action conditions
```

Here, a role does not encapsulate the entire decision. For example, `expense-approve` indicates the user holds the reviewer capability; it does not prove the request belongs to their tenant or was not created by the reviewer themselves.

## 3. Designing Small, Meaningful Permissions

Create realm `permission-lab` and an API-representative client named `expense-api`. The following are client roles on `expense-api`:

| Role | Described Action | Additional API Conditions |
|---|---|---|
| `expense-create` | Create an expense request | Owner and tenant determined by server |
| `expense-read-own` | Read own expense request | Same tenant, matching owner `sub` |
| `expense-read-tenant` | Read requests within tenant | Must not cross assigned tenant |
| `expense-approve` | Approve a request | Same tenant, no self-approval, valid status, within limit |
| `expense-audit` | Read audit events | Restricted by tenant and returned fields |
| `expense-export` | Export permitted data | Restricted by tenant, fields, and export rules |

`expense-audit` does not mean reading every detail of expense requests. The audit endpoint must have its own data shape and return only permitted fields. Similarly, export permission does not implicitly grant access to all data sources or bypass redaction of sensitive data.

### 3.1. When to Use Realm Roles, Client Roles, or Composite Roles?

- Client roles suit permissions tied to a single API, avoiding confusion between permissions of different services.
- Realm roles suit well-governed cross-application concepts; they are not automatically interpreted identically by all APIs.
- Composite roles group roles for convenience when assigning functional profiles, but make inspecting effective permissions more complex.

This lab uses dedicated client roles without composites so verification stays transparent. If you later create a composite `expense-reviewer`, it should contain only approved roles such as `expense-read-tenant` and `expense-approve`. Never include `expense-export` just because "reviewers might seem to need it."

Modifying a composite's members expands privileges for many users without touching individual accounts. Therefore, adding a role to a composite is an authorization change that requires review.

### 3.2. Never Mix Business Roles with Platform Admin Roles

Do not assign `realm-management` client roles or `master` admin privileges to expense reviewers. The `expense-approve` role only has meaning at the business API when the API checks it. Names like `admin` or `manager` do not create or restrict any privileges by themselves.

## 4. Designing Groups Around Required Permissions

Create the following hierarchy in the realm:

```text
/expense                        no roles assigned
  /employees                    create, read-own
  /reviewers                    read-tenant, approve
  /auditors                     audit
  /exporters                    export
```

In the diagram above, short names represent the corresponding `expense-*` client roles. When configuring in the UI, select roles from the exact `expense-api` client.

| Full Group Path | Group Role Mappings |
|---|---|
| `/expense/employees` | `expense-create`, `expense-read-own` |
| `/expense/reviewers` | `expense-read-tenant`, `expense-approve` |
| `/expense/auditors` | `expense-audit` |
| `/expense/exporters` | `expense-export` |

Do not assign permissions to the parent `/expense` group. Child group members can inherit roles from parent groups; assigning `expense-approve` to the parent risks turning all subordinate business groups into reviewers.

### 4.1. One User May Belong to Multiple Groups

A reviewer may also be an employee allowed to submit requests. When placed in both `employees` and `reviewers`, that user receives the union of both groups' permissions. Keycloak does not automatically understand that a permission from one group must be negated by another.

Prohibiting self-approval is a dynamic per-resource condition checked at the API. Never solve this by assuming reviewers will never submit requests.

### 4.2. Groups Do Not Auto-Expire Membership

If export access is needed only for a time window, you need an approver, a revocation timestamp, and an enforcement mechanism to remove membership. A group named `temporary-exporters` or an attribute holding an expiration date does not make permissions vanish automatically.

### 4.3. Avoid Direct Grants When the Process Uses Groups

In this lab, all business permissions flow through groups. Do not assign extra roles directly to a user as an undocumented workaround. When that user is later removed from the group, the directly assigned role may persist and produce misleading test results.

If an organization allows direct-grant exceptions, track exceptions as a distinct permission source with an owner, justification, and expiration.

## 5. Creating Test Accounts and Data

Create the following users in `permission-lab` with individual lab passwords:

| User | Group | Tenant in API's Trusted Store | Purpose |
|---|---|---|---|
| `alice` | employees | tenant-a | Standard employee |
| `bob` | employees | tenant-a | Another request owner |
| `carol` | employees, reviewers | tenant-a | Reviewer who can also submit requests |
| `dave` | reviewers | tenant-b | Tests tenant isolation |
| `erin` | auditors | tenant-a | Audits only; cannot approve or export |
| `frank` | No business groups | tenant-a | Tests successful auth without permissions |

Capture real user `sub` identifiers when integrating with the API. Values like `sub-alice` in the policy test script below are synthetic fixtures for policy testing.

In this lab, tenant and approval limit live in internal data managed by the API, mapped by `sub`. Never accept `tenantId`, `approvalLimit`, or `roles` sent by the browser as authoritative permission sources.

If another system uses token claims for tenant, ensure the claim source and attribute editing rights are strictly controlled. A user-editable attribute cannot automatically serve as a trusted authorization basis.

Synthetic expense request data:

| ID | Tenant | Owner | Amount (minor units) | Status |
|---|---|---|---:|---|
| E-101 | tenant-a | alice | 100000 | submitted |
| E-102 | tenant-a | bob | 200000 | submitted |
| E-103 | tenant-a | carol | 300000 | submitted |
| E-104 | tenant-a | bob | 200000 | approved |
| E-201 | tenant-b | dave | 100000 | submitted |

In the example, amounts are integers in the smallest currency unit defined by the application. Do not use floating-point numbers to represent money without an explicit precision and currency design.

## 6. Configuring Client Scopes to Constrain Permission Claims

Create public OIDC client `expense-web` representing the test web application. Use Authorization Code with PKCE `S256`; never pass client secrets to the browser. Register exact redirect URIs and web origins for the login app.

The `expense-api` client defines the client roles and resource audience for this lab. API JWT verification does not require the browser to know this client's secret.

In the dedicated scope of `expense-web`:

1. Disable `Full Scope Allowed`.
2. Add role scope mappings for the exact six designed client roles of `expense-api`.
3. Verify the `roles` client scope or equivalent mapper places client roles into the access token.
4. Add an Audience mapper putting `expense-api` in the access token; do not add it to the ID token solely for API calls.
5. Audit any other attached client scopes to detect broader-than-intended permissions.

Tab names and field locations may change across versions. Verify effective configuration and actual token contents rather than merely checking that a named switch is toggled.

### 6.1. Role Scopes Do Not Grant Users New Permissions

A user may hold many permissions across the realm. Client scopes restrict which subset of permissions is included in tokens for a given client. They do not replace assigning roles to users or groups.

```text
Effective roles of alice in Keycloak:
  expense-create, expense-read-own

Allowed role scope of expense-web:
  all six business roles

Business roles in alice's access token:
  expense-create, expense-read-own
```

Adding `expense-approve` to the role scope list does not grant approval permission to `alice`. Conversely, if `carol` holds approval permission but the scope forbids emitting it into the token, the API receives a token lacking the permission and returns `403`.

### 6.2. OAuth Scopes and Roles Are Different Data Types

The `scope` string may contain `openid`, `profile`, `email`, or client scope names. It is not by itself the complete list of business roles. The API in this lab reads roles from:

```text
resource_access["expense-api"].roles
```

Never substitute `realm_access.roles` or roles from another client simply because of a matching string name. The API must read the exact permission namespace.

### 6.3. Expected Claims for a Reviewer

Illustrative payload, not a token for direct use:

```json
{
  "iss": "https://identity.example/realms/permission-lab",
  "aud": ["expense-api"],
  "sub": "subject-of-carol",
  "azp": "expense-web",
  "resource_access": {
    "expense-api": {
      "roles": [
        "expense-create",
        "expense-read-own",
        "expense-read-tenant",
        "expense-approve"
      ]
    }
  }
}
```

You do not need to emit full group paths into the token for the API to use this role model. If you configure a group mapper for display or other purposes, evaluate token size and leaked organizational metadata; a group claim is not automatically a resource access policy.

## 7. Inspecting Effective Permissions in Keycloak

For each user, verify all of the following sources:

| Permission Source | Question to Answer |
|---|---|
| Direct role assignments | Are there exceptions bypassing groups? |
| Group memberships | Do unintended groups or parent groups grant roles? |
| Composite roles | Do child roles expand privileges beyond the design table? |
| Default roles | Do newly created users automatically receive business roles? |
| Client scopes | Which roles appear in tokens for the client? |
| Administrative roles | Were platform roles accidentally assigned to business accounts? |

Use your running version's client scope evaluation tool, select `expense-web` and each user, and inspect effective roles and generated token shapes. This is a mapping check; previews do not prove a real HTTP request passed signature verification at the API.

Expected results must match:

- `alice` and `bob`: create, read-own.
- `carol`: create, read-own, read-tenant, approve.
- `dave`: read-tenant, approve.
- `erin`: audit.
- `frank`: no business client roles from `expense-api`.

Do not require tokens to have zero other roles across every claim, as the realm may carry account or auxiliary roles. What must be proven is that the API reads only permissions belonging to `expense-api`, and tokens do not accidentally include out-of-scope privileges.

## 8. Writing an Independently Testable Resource Policy

This section creates two JavaScript files run with Node.js, requiring no HTTP framework. The purpose is to test business policy explicitly. Principals in the tests are fixtures, not proof of JWT verification.

Create `policy.mjs`:

```javascript
const CLIENT = 'expense-api';

// Receives claims only after middleware has verified the access token.
// record comes from the internal identity store keyed by sub, never from request body.
export function principalFromVerifiedClaims(claims, record) {
  if (!record || record.active !== true || !claims.sub || !record.tenantId) {
    return null;
  }

  const raw = claims.resource_access?.[CLIENT]?.roles;
  const roles = Array.isArray(raw)
    ? raw.filter(role => typeof role === 'string')
    : [];

  return {
    subject: claims.sub,
    tenantId: record.tenantId,
    active: true,
    approvalLimitMinor: record.approvalLimitMinor ?? 0,
    roles: new Set(roles)
  };
}

export function can(principal, action, target) {
  if (!principal || principal.active !== true ||
      !principal.subject || !principal.tenantId ||
      !(principal.roles instanceof Set)) {
    return false;
  }

  // Both single resources and collections must have a trusted target tenant.
  if (!target || target.tenantId !== principal.tenantId) {
    return false;
  }

  const has = role => principal.roles.has(role);

  switch (action) {
    case 'create':
      return has('expense-create');

    case 'read':
      return has('expense-read-tenant') ||
        (has('expense-read-own') &&
         target.ownerSubject === principal.subject);

    case 'approve':
      return has('expense-approve') &&
        typeof target.ownerSubject === 'string' &&
        target.ownerSubject.length > 0 &&
        target.ownerSubject !== principal.subject &&
        target.status === 'submitted' &&
        Number.isSafeInteger(target.amountMinor) &&
        target.amountMinor >= 0 &&
        Number.isSafeInteger(principal.approvalLimitMinor) &&
        principal.approvalLimitMinor >= 0 &&
        target.amountMinor <= principal.approvalLimitMinor;

    case 'audit':
      return has('expense-audit');

    case 'export':
      return has('expense-export');

    default:
      return false;
  }
}
```

Limitations to understand before integration:

- `principalFromVerifiedClaims` does not verify signatures. Never pass unverified decoded JWT data into this function.
- `record` must be looked up by the verified `sub` within the trusted issuer domain. With multiple issuers, the identity key must include the issuer to prevent `sub` collisions across domains.
- `target` must be loaded from the database or built server-side; never trust caller-supplied tenant or owner values.
- `audit` and `export` only authorize actions on the tenant's collection; field-level and output restrictions must still be enforced at the query and serialization layers.
- Approval must also be atomic with status checking to prevent two concurrent requests from approving stale state.

Decisions default to deny. A newly added action not listed in the switch is never allowed merely because a user holds many roles.

## 9. Running the Policy Test Suite

Create `policy.test.mjs` in the same directory:

```javascript
import assert from 'node:assert/strict';
import { can, principalFromVerifiedClaims } from './policy.mjs';

function makePrincipal(subject, tenantId, roles, limit = 0) {
  return principalFromVerifiedClaims({
    sub: subject,
    resource_access: { 'expense-api': { roles } }
  }, {
    active: true,
    tenantId,
    approvalLimitMinor: limit
  });
}

const alice = makePrincipal('sub-alice', 'tenant-a', [
  'expense-create', 'expense-read-own'
]);
const carol = makePrincipal('sub-carol', 'tenant-a', [
  'expense-create', 'expense-read-own',
  'expense-read-tenant', 'expense-approve'
], 500000);
const dave = makePrincipal('sub-dave', 'tenant-b', [
  'expense-read-tenant', 'expense-approve'
], 500000);
const erin = makePrincipal('sub-erin', 'tenant-a', ['expense-audit']);
const frank = makePrincipal('sub-frank', 'tenant-a', []);

const own = {
  id: 'E-101', tenantId: 'tenant-a', ownerSubject: 'sub-alice',
  amountMinor: 100000, status: 'submitted'
};
const colleague = {
  id: 'E-102', tenantId: 'tenant-a', ownerSubject: 'sub-bob',
  amountMinor: 200000, status: 'submitted'
};
const reviewerOwn = {
  id: 'E-103', tenantId: 'tenant-a', ownerSubject: 'sub-carol',
  amountMinor: 300000, status: 'submitted'
};
const otherTenant = {
  id: 'E-201', tenantId: 'tenant-b', ownerSubject: 'sub-dave',
  amountMinor: 100000, status: 'submitted'
};

const cases = [
  ['employee creates in own tenant', alice, 'create', { tenantId: 'tenant-a' }, true],
  ['employee reads own record', alice, 'read', own, true],
  ['employee cannot read colleague', alice, 'read', colleague, false],
  ['employee cannot approve', alice, 'approve', colleague, false],
  ['reviewer reads same tenant', carol, 'read', colleague, true],
  ['reviewer approves colleague', carol, 'approve', colleague, true],
  ['reviewer cannot approve own', carol, 'approve', reviewerOwn, false],
  ['reviewer cannot cross tenant', carol, 'read', otherTenant, false],
  ['other reviewer cannot cross tenant', dave, 'approve', colleague, false],
  ['reviewer cannot exceed limit', carol, 'approve', { ...colleague, amountMinor: 600000 }, false],
  ['reviewer cannot approve twice', carol, 'approve', { ...colleague, status: 'approved' }, false],
  ['reviewer cannot approve missing owner', carol, 'approve', { ...colleague, ownerSubject: undefined }, false],
  ['auditor reads audit collection', erin, 'audit', { tenantId: 'tenant-a' }, true],
  ['auditor cannot read business record', erin, 'read', colleague, false],
  ['auditor cannot export', erin, 'export', { tenantId: 'tenant-a' }, false],
  ['authenticated user without roles denied', frank, 'read', own, false],
  ['missing principal denied', null, 'read', own, false],
  ['disabled principal denied', { ...carol, active: false }, 'read', colleague, false],
  ['unknown action denied', carol, 'delete', colleague, false],
  ['missing target denied', carol, 'read', null, false]
];

for (const [name, principal, action, target, expected] of cases) {
  assert.equal(can(principal, action, target), expected, name);
}

// Matching role names on another client must not be accepted.
const wrongNamespace = principalFromVerifiedClaims({
  sub: 'sub-frank',
  resource_access: {
    'other-api': { roles: ['expense-read-tenant', 'expense-approve'] }
  },
  realm_access: { roles: ['expense-read-tenant'] }
}, { active: true, tenantId: 'tenant-a' });
assert.equal(can(wrongNamespace, 'read', colleague), false);

// Having roles without an internal identity record must also be denied.
assert.equal(principalFromVerifiedClaims({ sub: 'sub-frank' }, null), null);

console.log(`PASS: ${cases.length + 2} policy checks`);
```

Run:

```powershell
node policy.test.mjs
```

If executed properly with the code above, expected output is:

```text
PASS: 22 policy checks
```

This test suite proves the behavior of the policy functions against the stated fixtures. It does not test login flows, real Keycloak mappings, JWT verification, HTTP endpoints, or database query enforcement. Those layers must be tested separately during integration.

A least-privilege test suite must include both allowed and denied cases. Testing only that `carol` succeeds in approving proves neither tenant isolation, self-approval prohibition, nor export restrictions.

## 10. Connecting Policy to a Real API

Request processing order must be explicit:

```text
1. Extract bearer token.
2. Verify signature using realm's trusted keys.
3. Validate allowed algorithm, issuer, audience, and validity window.
4. Look up internal identity by verified issuer and sub.
5. Load resource via query appropriately constrained by tenant.
6. Invoke policy with principal and resource from trusted sources.
7. Execute state mutation only if allowed.
8. Log allow or deny event with sufficient detail for investigation.
```

The API must verify audience `expense-api` and never accept `expense-web`'s ID token as a bearer token. Having the right role cannot compensate for a token with the wrong issuer or audience.

For creation requests, the API derives tenant and owner from the principal. If the request body supplies `ownerSubject` or `tenantId`, ignore or reject them per the API contract; never let a caller create requests under another person's identity.

For list queries, apply constraints directly in the query. For instance, a user holding only `expense-read-own` must execute a query filtered by both tenant and owner rather than loading all rows and relying on the UI to filter.

For approvals, checking and updating must maintain consistency. One implementation is a conditional update matching `submitted` status, tenant, and record version within the same transaction. If the condition no longer holds, return an appropriate conflict response rather than still setting `approved` based on a stale check.

### 10.1. Distinguishing HTTP Responses

| Situation | Typical Response |
|---|---|
| Missing or invalid token | 401 |
| Valid token lacking permission | 403 |
| Out-of-scope or non-existent object | May return 404 under anti-enumeration policy |
| Business state changed mid-operation | 409 or code per application contract |

Policy regarding `403` vs `404` must remain consistent, while internal logs retain enough detail to distinguish root causes. Never return details of another tenant's data merely to explain why a request was denied.

## 11. Testing Permission Changes and Revocation

Perform the following experiments in the lab environment, recording before and after state each time:

| Change | Observation Required |
|---|---|
| Remove `carol` from reviewers | New token no longer contains `read-tenant` and `approve` |
| Remove only the Approve button in web UI | Provides no protection if API lacks checks; test API directly |
| Assign role directly, then remove group | Direct role may persist; identifies redundant permission source |
| Assign `approve` to parent group `expense` | Child group members may inherit unintended permissions |
| Add `export` to a widely used composite | Members gain export permission without modifying accounts |
| Add user to `exporters`, then remove | New token reflects revocation; check for leftover direct roles |
| User holds identically named role in `other-api` | Grants no permission in `expense-api` |

After every mapping change, obtain a new access token or re-run mapping evaluation. Already-issued JWTs do not mutate their contents when group memberships change. An old token may continue carrying revoked roles until expiration depending on how the API verifies tokens and actual revocation policy.

Logging out or disabling a user in Keycloak does not guarantee that every locally verified access token is immediately rejected. In the policy sample, the `active` flag from the internal store lets the API add its own status check, though immediacy still depends on how that record is loaded or cached. Never claim instant revocation if stale cached data is used.

Define acceptable privilege persistence windows, token lifetimes, status checks, and application session handling. This is part of least privilege over time, not just across role lists.

## 12. Separation of Duties and Detecting Conflicting Configuration

Roles and groups are normally additive. There is no automatic rule that `auditor` negates `reviewer`. If the organization forbids one person from both auditing and approving, prevent concurrent assignment through provisioning workflows, change controls, or dedicated policy enforcement.

Conflict detection must inspect full effective permissions, not merely tokens filtered by one client scope. A scope may omit an audit role from a token without removing that permission from the identity in Keycloak.

Distinguish two types of separation:

- Static separation: prohibits holding two conflicting permission sets within the same scope simultaneously.
- Dynamic separation: allows holding multiple permissions but prohibits performing two conflicting roles on the same transaction, such as creating and approving the same item.

The lab demonstrates dynamic separation via `ownerSubject !== principal.subject`. For multi-level approvals, record the creator and each approver in transaction data; a `senior-approver` role does not automatically enforce independence across steps.

## 13. Review and Completion Evidence

Compile a results table rather than merely screenshotting role lists:

| Evidence | Minimum Content |
|---|---|
| Permission design | Which roles map to which actions, and which conditions reside in the API |
| Group mapping | Parent/child groups, direct roles, membership rules |
| User permissions | Effective permissions of each test account and their sources |
| Token | Issuer, audience, and redacted role claim shape |
| Policy tests | Allowed cases, denied cases, and actual execution output |
| Integration tests | Real API rejecting invalid tokens and unauthorized actions |
| Revocation | New permissions after unmapping and handling of existing tokens |

Final acceptance criteria:

1. No business account receives Keycloak administrative privileges outside design.
2. Users without roles receive no default privileges.
3. Permissions from other clients are never accepted due to matching names.
4. Reviewers cannot cross tenants, self-approve, or exceed approval limits.
5. Audit and export remain distinct privileges, never implicitly bundled into manager roles.
6. Parent groups, composites, default roles, and direct grants are all audited.
7. Post-revocation behavior is accurately documented alongside token lifetimes and caching.

Least privilege is proven when a person can perform exactly their required tasks and is blocked at all remaining boundaries. Roles and groups serve as inputs to that decision; protecting specific resources must still be enforced and verified at the API.