# Fine-Grained Admin Permissions and Effective Permission Verification

## 1. From Permission on a Resource Type to Permission on a Specific Resource

An integration engineer needs to view the configuration of the `billing-web` client, without managing every client in the realm. If an overly broad admin role is granted just to make the screen work immediately, permission scope can exceed need.

Fine-grained admin permissions are Keycloak's detailed administrative authorization mechanism. The goal is to express permissions such as which principal may perform which administrative action on which resource or set of resources, within the capabilities supported by the version.

Distinguish between:

| Mechanism | Examples | Scope to understand |
| --- | --- | --- |
| Built-in admin role | `manage-users`, `manage-clients`, `realm-admin` | Typically grants broad capabilities over a resource group or realm |
| Fine-grained admin permission | Viewing a designated client | Depends on resource, action, policy, and how the endpoint evaluates |
| Application business permission | Approving invoices or reading documents | Enforced by the application or Authorization Services for business data |

Fine-grained admin permissions are not an automatic way to turn every broad role into a narrow permission. Nor do they replace authorization in the application's business API.

## 2. Check the Feature Generation Before Configuring

Keycloak has generations of fine-grained admin mechanisms, typically distinguished as V1 and V2 in documentation or corresponding feature configuration. Do not treat them as two different UIs over an identical model.

Differences to check include:

- How permissions are enabled and managed.
- Supported resource types.
- Administrative actions or scopes that can be granted.
- How policies identify principals.
- How permissions apply to a single resource, a set of resources, or a resource type.
- How listings, ID-based access, and related operations are evaluated.
- Behavior when broad administrative roles coexist.

In the older model, permission management configurations may appear attached to individual resources. In the other model, the permission management UI and workflow are organized more centrally. Follow the guide for the exact deployed version rather than copying steps and tweaking internal objects until the screen resembles an example.

Do not assume V1 configurations convert automatically to V2 with equivalent meaning. Upgrading or switching generations is a security model change requiring planning and re-testing.

Menu names in the Admin Console or scope names are not sufficient proof of behavior. The final outcome must be confirmed against the real API.

## 3. The Resource, Action, Policy, and Permission Model

A fine-grained administrative permission can be understood through four components:

| Component | Question | Example |
| --- | --- | --- |
| Resource | Which resource or resource set? | Client `billing-web` |
| Action or scope | What kind of operation is permitted? | Viewing configuration per supported capability |
| Policy | Which principal or condition satisfies it? | Members of the integration operations group |
| Permission | Which resource/action is linked to which policy? | That group may view the selected client |

Not every resource type has the same set of actions. Viewing clients, managing users, changing group membership, and assigning roles can follow different verification paths.

In particular, "manage" does not automatically mean editing a single field. If the requirement allows updating only one specific attribute yet the actual scope permits broader updates, that permission does not satisfy the intended restriction.

Target example:

```text
Realm: training
Actor: integration-operator
Assigned resource: billing-web
Allowed: agreed configuration-viewing operations
Not allowed:
  editing or deleting billing-web
  viewing or editing out-of-scope clients
  managing users, roles, IdPs, or realms outside contract
```

Sensitive data such as client secrets must be classified separately. Do not infer that every GET endpoint is a low-risk read or that a scope named "view" automatically excludes all credentials.

## 4. Effective Permissions Come from Multiple Paths

When an operation succeeds, the permission may not have come from the fine-grained permission just created. It may come from an existing broad role or another inheritance path.

Audit the following:

```text
Direct roles
Roles via composites
Roles via groups and related inheritance relationships
Administrative permissions granted at target realm scope
Permissions from master or multi-realm administration model when applicable
Related fine-grained admin permissions
Token, role scope mappings, and context used by the endpoint
```

A narrow denying policy does not automatically become an "always-winning deny" over every broad administrative role. In administrative check paths, a broad role may already suffice to allow the operation without being constrained as the configurator expected.

Therefore, to prove an identity can only view `billing-web`, first remove unnecessary permission-granting paths that could allow viewing or managing all clients.

Do not remove only direct roles. A composite such as `integration-team-admin` may contain broad privileges inside it. Expand effective roles and inspect actual group memberships.

## 5. Do Not Read Full Administrative Permissions from the JWT Alone

A token helps identify the principal and may contain administrative roles. Example excerpt:

```json
{
  "iss": "https://sso.example.com/realms/training",
  "sub": "<operator-id>",
  "resource_access": {
    "realm-management": {
      "roles": ["query-clients"]
    }
  }
}
```

This excerpt is not a complete list of all effective administrative permissions. Some fine-grained decisions are evaluated by server-side permission and policy configurations, not necessarily enumerated as individual ACLs inside the token.

Conversely, merely seeing `realm-admin` absent from the token does not prove the caller has minimal permissions. Other roles or other policies may still permit broad operations.

When diagnosing, examine simultaneously:

1. Actual caller identity.
2. Granted roles and effective roles in the token.
3. Server-side permissions/policies.
4. Action and resource checked by the endpoint.
5. Actual outcome on data.

Decoding a JWT is only for observation. Do not paste real tokens into public tools, and do not treat decoding as signature verification.

## 6. Design the Permission Set Before Touching Configuration

Build a concrete requirement table for the `integration-operator` example:

| Request or operation group | Expectation |
| --- | --- |
| Read `billing-web` client config per contract | Allow |
| Search assigned client if needed by UI | Return only permitted information per requirement |
| Read other client configuration | Deny or do not disclose data per policy |
| Edit redirect URI or mapper of `billing-web` | Deny |
| Delete `billing-web` | Deny |
| Read or rotate client credentials | Requires separate decision; not auto-approved as a read operation |
| Manage roles, users, IdPs, or realm | Deny outside contract |

This table is the benchmark for evaluating whether the mechanism is capable enough. If a required scope also opens out-of-contract operations with no way to narrow it, change the model rather than ignoring the failing case.

An intermediary service returning only allowed fields can be used if the platform's fine-grained capabilities do not meet field-level requirements. That service still must protect the privileged identity it uses.

## 7. Workflow for Configuring a Limited Delegation

### Step 1: Identify the actor

Select the exact user, group, or workload needing administration. If using a service account, check whether the version's policy mechanism identifies and applies properly to that principal.

Do not test with a fully privileged account and assume a restricted account follows the same evaluation path.

### Step 2: Audit baseline permissions

Inspect existing administrative roles. Remove unnecessary broad permissions before evaluating fine-grained permissions.

Some UI views or search operations may require appropriate query permissions. Do not confuse a query role with permission to view or manage all data. Grant it only after understanding its impact and checking actual responses.

### Step 3: Select supported resources and actions

Choose the specific client or resource scope matching the requirement. Verify internal IDs and actual objects, not merely matching display names.

If using a resource set or general rule, confirm it does not inadvertently include other clients or newly created out-of-scope resources.

### Step 4: Create policies and link permissions

Use the appropriate policy type with a trusted data source. If multiple policies or aggregation layers exist, verify how result combination is supported by that feature generation.

Do not rely on a policy named `deny-other-clients` to infer that all other permissions are overridden.

### Step 5: Obtain a fresh token and test the API

Use a fresh session or token to test the current configuration. Then test old tokens separately if the goal is to measure revocation effectiveness.

Do not stop when the menu renders as expected. Test the API directly with the same identity.

## 8. Test ID-Based Endpoints and List Endpoints Separately

Example reading a client by internal ID:

```http
GET /admin/realms/training/clients/<billing-web-internal-id> HTTP/1.1
Host: sso.example.com
Authorization: Bearer <operator-access-token>
```

Then test another client:

```http
GET /admin/realms/training/clients/<other-client-internal-id> HTTP/1.1
Host: sso.example.com
Authorization: Bearer <same-operator-access-token>
```

Blocked ID-based access does not prove the list API leaks no information. Test appropriate queries:

```http
GET /admin/realms/training/clients?clientId=billing-web HTTP/1.1
Host: sso.example.com
Authorization: Bearer <operator-access-token>
```

Inspect list contents, counts, pagination, and returned fields against the contract.

Depending on version and query permissions, the UI may require capabilities that a "single-resource only" model does not satisfy cleanly. If enabling navigation exposes data beyond requirements, do not treat that as an acceptable default cost; review the access method or use a more restricted interface.

## 9. Related Operations May Require Separate Checks

A resource rarely has just one endpoint. A client can involve configuration, roles, scopes, mappers, credentials, and related data operations. A user involves profiles, credentials, memberships, role mappings, and other sensitive actions.

Therefore, testing a single GET or PUT command does not prove the entire scope is correct.

Example matrix by resource type:

| Resource group | Paths to examine |
| --- | --- |
| User | View profile, edit fields, credentials, role mappings, groups, impersonation when available |
| Group | View group, members, membership management, parent/child groups, and inherited roles |
| Role | Role assignment, composites, indirect permission effects |
| Client | View, configuration, roles, mappers, client scopes, and credentials |
| Organization if supported | Metadata, members, invitations, and linked resources |

Specific action names and support levels must come from the real version; do not assume the word "manage" has the same effect on every resource.

In particular, an operation on a user may affect an account shared across multiple organizations. Fine-grained admin permissions do not automatically provide tenant isolation if conditions only check whether the target relates to a group or organization while the action impacts the entire identity.

## 10. Check Both Sensitive Data and Indirect Escalation

An identity permitted only to view configuration can still pose a risk if it can read client secrets, registration tokens, or other credentials. Sensitive endpoints must be tested and evaluated against the specific contract.

An identity permitted to manage group memberships can indirectly alter permissions if a group holds privileged roles. A role allowed for assignment can become dangerous after composite contents change.

Questions to ask:

- Can the caller assign a broader role to themselves or someone else?
- Can they modify groups or attributes that policies trust?
- Can they affect administrative accounts or privileged service accounts?
- Can they alter configuration so that issued tokens gain additional permissions?
- Can they read secrets and then use another identity to bypass initial limits?

Do not inspect only the direct permissions of a single request. Consider subsequent capabilities opened by that request's results.

## 11. Policy Evaluation Tools and Real API Calls Complement Each Other

If the feature generation provides a permission evaluation UI or tool, it is useful to see which policies participate and why a result is produced.

However, evaluation output alone does not prove:

- That a real token carries the exact identity and roles simulated in context.
- That the endpoint invokes the exact permission check expected by the configurator.
- That list access and ID-based access share the same boundary.
- That the API is not permitted via another broad role.
- That side effects are blocked before modifying data.

A sound process moves from policy evaluation to real HTTP requests and compares before/after data state.

If an individual policy denies yet the API still allows access, do not immediately conclude the system ignores configuration. First look for another permission-granting path, the actual target resource, the session/token in use, and the current feature mode.

## 12. Revocation and Effective Timing

Administrative permissions may depend on roles in tokens, server-side policies, caches, or other data. Therefore, post-change effective timing should not be inferred from a single place.

Run two separate test groups:

```text
Group A: obtain a fresh token after the change
Goal: what permissions does the current configuration grant?

Group B: use a token that existed before the change
Goal: how long do old permissions remain effective and through which path?
```

Do not assume every policy change takes effect only after issuing a new token, nor assume every role removal immediately strips old tokens of access at all endpoints. Measure actual behavior for the version and configuration.

For sensitive delegations, determine revocation latency, token lifetimes, caches, and emergency blocking procedures. UI logout does not prove tokens have been revoked on every usage path.

## 13. Resource Lifecycle and Configuration Changes

A client deleted and recreated with the same client ID may have a different internal ID. Permissions must be reviewed against actual objects rather than assuming identical names carry the old permissions.

Changes requiring re-testing include:

- Adding or editing composite roles.
- Changing group membership of the actor or target.
- Adding resources to a protected set.
- Changing shared policies.
- Modifying client scopes or role scope mappings.
- Upgrading Keycloak or switching fine-grained admin permission generations.

A shared policy can affect multiple permissions. Before changing it, identify references and impacted cases; do not edit a general policy as a quick fix for one case while ignoring other targets.

Do not edit internal structures managed by the feature as a substitute for supported UI or APIs unless explicitly guided for the exact version and with full understanding of impact. Storage-valid configurations are not guaranteed to be upgrade-safe.

## 14. Effective Permission Verification Matrix

| Test case | Expected result |
| --- | --- |
| Actor reads assigned resource | Succeeds and returns only in-contract data |
| Actor reads out-of-scope resource by known ID | No unauthorized access |
| Actor queries lists and pagination | Does not expose data outside policy |
| Actor tries to edit or delete view-only resource | Denied, no changes made |
| Actor calls credentials endpoint | Outcome matches dedicated decision on sensitive data |
| Actor attempts role mapping or membership causing escalation | Blocked outside contract |
| Actor gains a broad role via composite | Effective permission change detected; do not assume narrow policy still constrains as before |
| Revoke role or permission | New effectiveness and old token measured separately |
| Service account uses same delegation if supported | Service identity and scope evaluated accurately |
| Same configuration after upgrade or generation switch | Results match re-tested contract |
| Call API directly, bypassing menus | Same permission boundary maintained |
| Resource recreated or re-linked | Permissions bind to correct object without unintended exposure |

Use dedicated test data for write operations. Inspect both responses and resource state; do not accept an error status code if side effects occurred.

## 15. Reporting Permissions by Proven Capabilities

A concise report might state:

```text
Actor: integration-operator
Target realm: training
Feature generation/configuration: identified in environment
Allowed: listed view operations on billing-web
Denied: write operations and out-of-scope resources tested
Sensitive endpoints: results and limits recorded separately
Broad grant paths: audited roles, composites, and groups
Revocation: timing and behavior of new/old tokens recorded
Remaining gaps: platform capabilities unable to express requirement, if any
```

Do not include tokens, secrets, or full user profiles in reports. Audits should suffice to link actor, target, action, outcome, and request correlation ID.

Fine-grained admin permissions help narrow administrative capabilities when used correctly for the supported version and scope. Effective permissions must be evaluated from all granting paths and real API behavior; a narrow permission or hidden menu alone is not proof that an identity is constrained.