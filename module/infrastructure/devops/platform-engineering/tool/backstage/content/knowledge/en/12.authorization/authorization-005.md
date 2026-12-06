# Using Allow, Deny, and Conditional Decisions

> **Module:** DEVOPS_BACKSTAGE  
> **Chapter:** Authorization  
> **Objective:** Understand and use the three decision types of the Backstage Permission Framework to control actions on Software Catalog, Software Templates, and DevOps plugins. This lesson focuses on the meaning of `ALLOW`, `DENY`, and `CONDITIONAL`, how plugins enforce decisions, and how to test to avoid data leaks or unintended operations.

## 1. Three Decisions in the Authorization Model

The Backstage Permission Framework receives authorization requests from plugins, forwards them to the permission policy, and returns decisions for plugins to enforce. The policy determines whether a user is allowed to perform an action; the plugin backend is responsible for applying that decision to real data or operations.

There are three key result types:

| Decision | Meaning | When to use |
| --- | --- | --- |
| `ALLOW` | Allow the action for the queried permission | Policy already has enough information to confirm the user is permitted |
| `DENY` | Deny the action | Policy determines the user is not allowed or fails requirements |
| `CONDITIONAL` | Delegate conditions to the resource-owning plugin to evaluate per resource | Access depends on resource attributes such as owner, status, or label |

`CONDITIONAL` is not an unconditional approval. It is a conditional decision: the plugin must apply the conditions to resources before returning data or executing an action.

For example, a policy may not know which Group a specific component belongs to when receiving a request. Instead of loading the component inside the policy to decide itself, the policy returns the condition “allow only if the user is the owner.” The Catalog plugin applies that condition to entities and returns only matching ones.

~~~mermaid
flowchart TD
  Request["Request<br/>principal + permission"] --> Policy["Permission policy"]
  Policy --> Decision{"Policy decision"}
  Decision -->|"ALLOW"| Allow["Allow per permission"]
  Decision -->|"DENY"| Deny["Deny"]
  Decision -->|"CONDITIONAL"| Condition["Rule + parameters"]
  Condition --> Plugin["Resource-owning plugin"]
  Plugin --> Evaluate{"Resource satisfies condition?"}
  Evaluate -->|"Yes"| ResourceAllow["Allow this resource"]
  Evaluate -->|"No"| ResourceDeny["Hide or deny resource"]
~~~

## 2. Understanding Responsibilities: Policy Decides, Plugin Enforces

The Permission Framework separates two responsibilities:

- **Decision:** the policy answers requests based on principal and permission.
- **Enforcement:** the plugin backend ensures actual data or operations obey the decision.

For example, the policy returns `DENY` for the Catalog entity delete permission. The Catalog backend must check the permission before deleting the entity. If the plugin queries the policy yet still performs the action upon receiving `DENY`, the policy has no effect.

Conversely, a policy returning `CONDITIONAL` for reading entities is meaningful only when the Catalog plugin filters entities by those conditions before returning results. If the backend returns all entities and lets the frontend hide rows, data has already been exposed via the API.

~~~mermaid
sequenceDiagram
  participant User as User
  participant UI as Frontend
  participant Plugin as Plugin Backend
  participant Permission as Permission Backend
  participant Policy as Policy
  participant Data as Data Store

  User->>UI: Request to view or modify resource
  UI->>Plugin: Call API
  Plugin->>Permission: authorize(permission, credentials)
  Permission->>Policy: Evaluate policy
  Policy-->>Permission: ALLOW / DENY / CONDITIONAL
  Permission-->>Plugin: Decision
  alt ALLOW
    Plugin->>Data: Read or modify data
    Data-->>Plugin: Result
    Plugin-->>UI: Return result
  else DENY
    Plugin-->>UI: Deny access
  else CONDITIONAL
    Plugin->>Data: Apply rule/condition
    Data-->>Plugin: Only matching resources
    Plugin-->>UI: Return filtered data
  end
~~~

The Permission Framework does not automatically protect every endpoint in Backstage. Plugins must declare permissions and integrate enforcement at protected points. Plugin endpoints that have not integrated permission checks still require separate review.

## 3. ALLOW: Definitive Permission Decision

`ALLOW` fits when the policy already has sufficient information to allow an action without further checks on individual resources.

For example, an organization lets all internal employees read an internal public service catalog. Once the policy verifies the principal belongs to a valid employee group, it can return `ALLOW` for reading that catalog.

Simple policy example:

~~~typescript
import {
  AuthorizeResult,
  PolicyDecision,
} from '@backstage/plugin-permission-common';

import {
  PermissionPolicy,
  PolicyQuery,
  PolicyQueryUser,
} from '@backstage/plugin-permission-node';

export class CustomPolicy implements PermissionPolicy {
  async handle(
    request: PolicyQuery,
    user?: PolicyQueryUser,
  ): Promise<PolicyDecision> {
    if (
      request.permission.name === 'catalog.entity.read' &&
      user
    ) {
      return { result: AuthorizeResult.ALLOW };
    }

    return { result: AuthorizeResult.DENY };
  }
}
~~~

This example illustrates how to return a decision. In a real application, do not allow “any authenticated user to read every entity” if the Catalog contains data restricted by group, environment, or classification. Inspect the permission type, identity, and actual data policy.

### 3.1. ALLOW Does Not Mean Every Action Is Permitted

A principal may be allowed to read yet denied updates or deletions. For example:

| Permission | Example decision |
| --- | --- |
| `catalog.entity.read` | `ALLOW` |
| `catalog.entity.update` | `CONDITIONAL` by owner |
| `catalog.entity.delete` | `DENY` |
| `scaffolder.task.create` | `ALLOW` for approved templates |
| `platform.deployment.production` | `DENY` if lacking release role |

Separate permissions by action. A decision allowing read must never be reused to infer write, delete, template execution, or deploy permissions.

### 3.2. Avoid Unintentional Allow-by-Default

A policy might be written as:

~~~typescript
if (request.permission.name === 'catalog.entity.delete') {
  return { result: AuthorizeResult.DENY };
}

return { result: AuthorizeResult.ALLOW };
~~~

This snippet only blocks entity deletion; every other permission is allowed. That is an **allow-by-default** model. It is handy in learning examples or when a policy intentionally restricts only one action, but it can create security gaps when new plugins add permissions the policy does not know about yet.

For sensitive operations, it is usually better to use a permission allowlist and deny by default:

~~~typescript
const explicitlyAllowed = new Set([
  'catalog.entity.read',
  'catalog.entity.refresh',
]);

if (explicitlyAllowed.has(request.permission.name)) {
  return { result: AuthorizeResult.ALLOW };
}

return { result: AuthorizeResult.DENY };
~~~

This is still a basic example. Real policies must consider principal, resource type, environment, and business conditions. When adding plugins or upgrading Backstage, review new permissions to decide whether to grant them.

## 4. DENY: Definitive Denial

`DENY` is used when the policy knows the action is not permitted. For example:

- A user without the release role cannot deploy to production.
- Users cannot delete entities if the organization forbids direct deletion.
- Guest accounts cannot create internal repositories.
- Unauthenticated or unmapped principals cannot perform actions requiring identity.
- Permissions unrecognized by the policy are not automatically granted under a default-deny model.

Example blocking Catalog entity deletion:

~~~typescript
if (request.permission.name === 'catalog.entity.delete') {
  return {
    result: AuthorizeResult.DENY,
  };
}
~~~

In a full policy, prefer permission constants and type-guard helpers exported by the corresponding packages when plugins provide them, rather than relying on hand-written permission name strings. This provides type checking and reduces bugs when permissions are renamed or packages updated.

### 4.1. DENY Differs from System Errors

Do not turn technical errors into `ALLOW` just to keep the UI working. Nor should you confuse a network error talking to the permission backend with a valid `DENY` decision.

| Situation | Interpretation |
| --- | --- |
| Policy returns `DENY` | Intentional denial decision |
| Permission backend timeout | No decision received; handle per system/plugin fail-safe |
| Principal cannot be determined | Missing trusted identity; do not infer permissions |
| Resource does not exist | Return appropriate resource error; do not use `ALLOW` to skip checks |
| Plugin has not registered permission | Integration/configuration error to investigate |

For actions with side effects such as creating repositories, deleting entities, issuing secrets, or deploying, do not execute the action when permissions cannot be verified. Log enough to investigate without logging tokens or sensitive data.

## 5. CONDITIONAL: Decision Based on Resource Attributes

Conditional decisions are used when the policy needs the plugin to check a condition on a specific resource.

For example:

- Allow editing a component only if the user is the owner.
- Allow reading deployments only if the component belongs to an authorized group.
- Allow updating a record only if the user is the author.
- Show only entities with a matching classification annotation.
- Allow deploying only when the resource belongs to the staging environment.

A conditional decision consists of:

1. **Permission:** the action being requested.
2. **Rule:** the check against a resource, e.g., `isEntityOwner`.
3. **Parameters:** data for the rule to evaluate, e.g., a list of ownership claims.
4. **Resource:** the object owned and inspectable by the plugin.

The policy does not necessarily have to load the resource or know the plugin's private data structures. The plugin receives the condition and applies it to its own data.

### 5.1. Conditional Is Not an Approval Workflow

A conditional decision does not mean “waiting for manager approval” or “allowed if someone agrees later.” It is a logical condition immediately evaluable against the resource.

If business logic requires approval—such as two approvers for production deployments—model an approval workflow separately. The permission policy can inspect stored, verified approval state and then return `ALLOW`, `DENY`, or an appropriate conditional decision.

### 5.2. Multiple Conditions

A policy can combine multiple rules, for example:

- User belongs to the owner Group.
- Resource has lifecycle `production`.
- Request environment is `staging`.
- Entity is not marked `archived`.

Access is granted only when the combined conditional logic evaluates to true. Design rules and condition combinations clearly, test missing-data cases, and avoid defaults that accidentally grant access.

## 6. Basic Permissions and Resource Permissions

Backstage distinguishes basic permissions from resource-attached permissions.

| Type | Characteristics | Appropriate decision |
| --- | --- | --- |
| Basic permission | Does not depend on a specific resource | `ALLOW` or `DENY` |
| Resource permission | Action on a specific resource; access may depend on resource attributes | `ALLOW`, `DENY`, or `CONDITIONAL` |

For example:

- Creating a Scaffolder task can be a basic permission because the task does not exist yet.
- Updating a Catalog entity is a resource permission because the policy needs to examine a specific entity.
- Reading a list of entities is a collection-style resource permission; the plugin can apply conditions to filter the list.
- Deploying a specific component can be a resource permission if the policy inspects the component's owner, lifecycle, or environment.

A permission is declared with `resourceType` to indicate it is checked in the context of that resource type. The plugin must register the resource type and corresponding rules so conditional decisions can be enforced.

## 7. Catalog Example: Only Owners Can Unregister Entities

A classic Backstage example is restricting entity unregistration by ownership. The policy retrieves the user's ownership claims and returns a conditional decision so Catalog checks the owner on the entity.

~~~typescript
import {
  AuthorizeResult,
  PolicyDecision,
  isResourcePermission,
} from '@backstage/plugin-permission-common';

import {
  catalogConditions,
  createCatalogConditionalDecision,
} from '@backstage/plugin-catalog-backend/alpha';

import {
  PermissionPolicy,
  PolicyQuery,
  PolicyQueryUser,
} from '@backstage/plugin-permission-node';

import { UserInfoService } from '@backstage/backend-plugin-api';

export class CustomPolicy implements PermissionPolicy {
  constructor(private readonly userInfo: UserInfoService) {}

  async handle(
    request: PolicyQuery,
    user?: PolicyQueryUser,
  ): Promise<PolicyDecision> {
    if (isResourcePermission(request.permission, 'catalog-entity')) {
      const ownershipEntityRefs = user
        ? (await this.userInfo.getUserInfo(user.credentials))
            .ownershipEntityRefs
        : [];

      return createCatalogConditionalDecision(
        request.permission,
        catalogConditions.isEntityOwner({
          claims: ownershipEntityRefs,
        }),
      );
    }

    return { result: AuthorizeResult.DENY };
  }
}
~~~

This example relies on Catalog condition exports currently placed in the `alpha` package in Backstage documentation. Verify the API and packages for your version before applying. The policy above intentionally defaults to denying any permission that is not a Catalog resource permission; real applications must add other valid permissions as needed.

### 7.1. What Happens When a User Has No Ownership Claims?

The example uses an empty array when there is no user or ownership claims cannot be obtained. The owner condition will then match no entities, granting no ownership-based access.

This is safer than treating missing identity as an owner. Check the identity resolver and Group memberships to ensure ownership claims are generated accurately.

### 7.2. Entity Creation Permissions Cannot Use the Same Owner Condition

An entity not yet created has no owner field to inspect. Therefore, entity creation permissions usually require definitive decisions. They can rely on principal, role, template allowlist, or namespace/organization restrictions to decide entity creation.

Do not attempt to build an `isEntityOwner` condition for a resource that does not exist yet. Check whether the permission has a resource type and use the corresponding decision.

## 8. How Must Plugins Support Conditional Decisions?

When building a custom backend plugin, merely declaring permissions is not enough. The plugin must provide the components so the framework knows what the resource is and how to evaluate conditions.

General steps:

1. Declare permissions with `createPermission`.
2. For resource permissions, declare `resourceType`.
3. Register permissions in `PermissionsRegistryService`.
4. Define `PermissionResourceRef` for the resource type.
5. Define rules with `createPermissionRule`.
6. Provide `apply` to evaluate a single resource.
7. Provide `toQuery` if you want to translate conditions into datastore filters.
8. Register `getResources`, the permissions list, and rules with the registry.
9. Export condition helpers so policy modules can build conditional decisions.
10. Call authorization in backend routes before returning data or executing actions.

Example owner rule for a Todo resource:

~~~typescript
export const isOwner = createPermissionRule({
  name: 'IS_OWNER',
  description: 'Only the owner can update this resource',
  resourceRef: todoListPermissionResourceRef,
  paramsSchema: z.object({
    userId: z.string(),
  }),
  apply: (resource: Todo, { userId }) => {
    return resource.author === userId;
  },
  toQuery: ({ userId }) => ({
    property: 'author',
    values: [userId],
  }),
});
~~~

- `apply` evaluates a specific resource.
- `toQuery` expresses the condition as a filter usable in queries.
- `paramsSchema` validates the rule's parameter structure.
- `resourceRef` binds the rule to the plugin and resource type.

Not every datastore supports the same query shapes. `toQuery` must match filters that the repository/data layer actually understands. If a condition cannot be translated into a query, the plugin must filter safely without leaking data via pagination.

## 9. Authorizing One Resource vs. Authorizing a Collection

How a plugin calls the permission service depends on whether it is operating on a single specific resource or a list of resources.

### 9.1. A Specific Resource

Example of a Todo update route sending a resource reference so the framework knows which resource is being checked:

~~~typescript
const decision = (
  await permissions.authorize(
    [
      {
        permission: todoListUpdatePermission,
        resourceRef: todoId,
      },
    ],
    { credentials },
  )
)[0];

if (decision.result !== AuthorizeResult.ALLOW) {
  throw new NotAllowedError('Unauthorized');
}

await todoList.update(todoId, input);
~~~

This example illustrates a flow where resource type/rules are registered and the plugin provides a resource lookup. In real implementations, use the exact resource reference type and conditional evaluation mechanism of your Backstage version. Never treat a conditional result as `ALLOW` if the plugin has not evaluated the rules.

### 9.2. A Collection or Paginated List

For collections, a plugin can call `authorizeConditional` to obtain conditions and pass them down to the data layer:

~~~typescript
const decision = (
  await permissions.authorizeConditional(
    [{ permission: todoListReadPermission }],
    { credentials },
  )
)[0];

if (decision.result === AuthorizeResult.DENY) {
  throw new NotAllowedError();
}

const result = await todoList.listTodos(
  decision.result === AuthorizeResult.CONDITIONAL
    ? decision.conditions
    : undefined,
);

res.json(result);
~~~

In this example:

- `DENY`: do not return the list.
- `ALLOW`: query within the data scope permitted by the permission.
- `CONDITIONAL`: convert `conditions` into a filter so only matching resources are fetched.

The list function name and how filters are passed are plugin examples. The data layer must actually apply the filter; never ignore `conditions`.

### 9.3. Why Filter Before Pagination?

Suppose a user is only allowed to view 10 components owned by their Group. If the backend fetches the first 20 components, paginates, and then filters in memory, the user may receive fewer than 10 results even though permitted components exist on the next page. Pagination metadata may also leak the total number of unauthorized entities.

Ideally, the plugin translates conditions into datastore query filters before counting total records, paginating, and returning results. This is why `toQuery` matters for large collections.

## 10. Applying Decisions in Backstage

| Feature | `ALLOW` example | `DENY` example | `CONDITIONAL` example |
| --- | --- | --- | --- |
| Software Catalog | Allow reading internal metadata | Forbid unregistering entities | View only entities owned by user's Group |
| Software Templates | Allow running dev project template | Forbid production cluster template | Run template only for allowed namespaces/teams |
| TechDocs | Allow reading internal docs | Block sensitive docs | Read docs only for entities in granted domains |
| CI/CD plugin | Allow viewing pipelines | Forbid production deploy | Deploy only services belonging to the right team and environment |
| Kubernetes plugin | Allow viewing cluster status | Forbid deleting namespaces | Act only on resources in granted namespaces |

This table shows design examples. Plugins are only protected when they declare permissions and enforce permission checks. Do not infer that enabling the Permission Framework automatically applies permissions to every plugin.

### 10.1. Software Templates May Require Multiple Permissions

One template run can involve multiple actions:

- Reading the template.
- Creating a Scaffolder task.
- Reading skeleton files from a repository.
- Creating a repository or pull request.
- Calling an internal or cloud system action.
- Writing information into the Catalog.

An `ALLOW` decision for creating a task does not mean every action inside the template is permitted. Plugins/actions may require separate permissions and must check them at execution time.

### 10.2. TechDocs and Data-Reading Plugins

If a policy restricts entities or documentation by owner/domain, the plugin must ensure both metadata APIs and document content obey the policy. Hiding TechDocs links on the frontend is insufficient if content endpoints can still be called directly.

## 11. Enabling the Permission Framework and Verifying the Active Policy

In Backstage configuration, enable the permission framework per your version's configuration:

~~~yaml
permission:
  enabled: true
~~~

The backend must register the permission backend and the corresponding policy module. Apps bootstrapped from templates may already register the default allow-all policy. When introducing a custom policy, check backend registration so the custom policy actually replaces the allow-all policy.

Modern backend structure example:

~~~typescript
backend.add(import('@backstage/plugin-permission-backend'));
backend.add(
  import('@internal/backstage-plugin-permission-backend-module-custom'),
);
~~~

Package names and module registration depend on the workspace. Verify against your scaffold and current version docs.

A configuration checklist:

- Permission backend is registered.
- Custom policy module is registered.
- Default allow-all policy no longer overrides the intended policy.
- `permission.enabled` is turned on per deployment guidelines.
- Identity resolver provides appropriate User/Group claims.
- Plugins declare permissions and integrate enforcement.
- Policy has a branch handling unknown permissions.
- `ALLOW`, `DENY`, and `CONDITIONAL` are all tested.

**Note:** The Permission framework does not automatically protect endpoints of plugins that have not integrated it. Check which plugins support permissions and which still need enforcement added.

## 12. Testing Decisions and Enforcement

A policy must be tested from both sides: the decision returned and the actual plugin behavior.

### 12.1. Basic Test Matrix

| Principal | Permission | Resource | Expected decision | Execution outcome |
| --- | --- | --- | --- | --- |
| Internal user | `catalog.entity.read` | Public entity | `ALLOW` | Entity returned |
| User outside owner group | `catalog.entity.delete` | Payments component | `DENY` | Not deleted |
| Member of owner group | `catalog.entity.delete` | Payments component | `CONDITIONAL` | Catalog checks owner before deleting |
| User without identity | Owner-based permission | Any component | `CONDITIONAL` with empty claims or `DENY` per policy | Not granted due to missing identity |
| Developer | `deployment.production` | `payments-api` | `DENY` | Does not invoke CI/CD |
| Release manager | `deployment.production` | `payments-api` | `ALLOW` when conditions met | Allowed per workflow |
| User | Permission unrecognized by policy | Any resource | `DENY` per default-deny | Not executed |

### 12.2. Testing Direct API Call Paths

- Call the API when the UI hides the action button.
- Call the API as a user outside the owner group.
- Call the API with an entity reference belonging to another group.
- Call the API with missing identity or an expired session.
- Call the API with a non-existent resource.
- Call the API when the permission backend times out.
- Call the API with pagination to confirm filters do not leak entities.

Results must be identical whether the request comes from a UI button, `curl`, a script, or another client.

### 12.3. Testing Conditions and Query Translation

If a plugin uses `toQuery`, verify:

- The query returns only resources satisfying the rule.
- Total record counts reflect the permitted dataset.
- Offset/limit does not omit permitted resources.
- Filters combine properly with business filters.
- Empty conditions or invalid parameters do not produce a query that widens access.
- Query planner and indexes handle production load.

## 13. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating `CONDITIONAL` as `ALLOW` | Plugin may return all data | Enforce applying conditions to resources |
| Checking permissions only on the frontend | Direct API calls still perform the operation | Enforce on the backend |
| Policy defaults to `ALLOW` for unknown permissions | New plugins may accidentally grant access | Default-deny for sensitive actions |
| Using conditions for non-resource permissions | No target object to evaluate | Use definitive decisions |
| Policy loads all resources itself | Increases coupling and load | Return conditions for the resource-owning plugin to evaluate |
| Filtering collections after pagination | Wrong totals, missing results, potential metadata leak | Translate conditions into datastore queries |
| Forgetting to register resource type/rules | Conditional decisions are not evaluated properly | Register resource reference, rules, and `getResources` |
| Failing to test permission backend timeout | Behavior may be inconsistent | Design fail-safe and test service failures |
| Allowing access when user claims are missing | Anonymous or mis-mapped users could gain access | Handle empty claims with default-deny |
| Assuming the framework protects all plugins automatically | Unintegrated endpoints remain open | Inventory plugins and verify enforcement |

## 14. Hands-On Exercise: Only Owners Can Delete Catalog Entities

### Objective

Configure a policy so only users with matching ownership claims can unregister entities. Other permissions are handled according to explicit lab rules.

### Step 1 — Check Identity and Owner

- Create the Payments Group and member Users.
- Ensure the sign-in resolver maps to the right User entity.
- Ensure `UserInfoService` returns ownership claims containing the appropriate User/Group.
- Create Component `payments-api` owned by Group Payments.

### Step 2 — Configure Permission Framework

- Enable the permission framework.
- Register the permission backend.
- Register the custom permission policy module.
- Verify the default allow-all policy is no longer used in place of the custom policy.
- Confirm the Catalog plugin has permission checks integrated.

### Step 3 — Create the Policy

- Receive the permission request and principal.
- Use `isResourcePermission` to match resource type `catalog-entity`.
- Retrieve `ownershipEntityRefs` from `UserInfoService`.
- Create a conditional decision using Catalog condition `isEntityOwner`.
- For permissions outside the lab scope, return decisions according to your chosen allowlist/default-deny.

### Step 4 — Test

1. A Payments member opens `payments-api` and tries to unregister it.
2. A non-Payments user tries to unregister the same entity.
3. A user without ownership claims tries to unregister.
4. A user tries to unregister an entity owned by another team.
5. Call the API directly to verify backend enforcement.

### Expected Results

| User | Entity | Result |
| --- | --- | --- |
| Payments member with ownership claim | `payments-api` | Allowed after Catalog evaluates condition |
| Non-Payments user | `payments-api` | Denied |
| User without claims | `payments-api` | Denied |
| Payments member | Another team's Component | Denied |
| Anonymous | Any entity | Not granted owner-based access |

### Completion Criteria

- Policy returns the right decision for each permission.
- Conditional decisions contain appropriate rules and parameters.
- Catalog backend actually applies the rules to entities.
- UI and direct API calls produce identical results.
- Non-owners cannot read/delete resources outside policy scope.
- Collection queries do not leak unauthorized entities or record counts.

## 15. Pre-Production Policy Checklist

- [ ] Clearly separate basic permissions and resource permissions.
- [ ] Each permission has an appropriate name, action, and resource type.
- [ ] Policy explicitly handles `ALLOW`, `DENY`, and `CONDITIONAL`.
- [ ] Unknown permissions are handled with default-deny where appropriate.
- [ ] Never treat `CONDITIONAL` as already-granted permission.
- [ ] Plugin backends enforce decisions on all protected endpoints.
- [ ] Resource permissions have registered resource references and rules.
- [ ] Rules have accurate `apply` and datastore-matching `toQuery` when needed.
- [ ] Collections are filtered before pagination and counting totals.
- [ ] Principal and ownership claims come from trusted identity.
- [ ] Anonymous or missing claims receive no owner-based permissions.
- [ ] Permission backend and custom policy module are registered properly.
- [ ] Default allow-all policy does not override the intended policy.
- [ ] Direct API calls, permission backend errors, and non-existent resources are tested.
- [ ] Audit logs record principal, permission, resource, decision, and request ID.
- [ ] Logs contain no tokens, cookies, or secrets.

## References

- [Backstage — Permission Concepts](https://backstage.io/docs/permissions/concepts/): permissions, policies, resources, rules, conditional decisions, and decision/enforcement.
- [Backstage — Permission Overview](https://backstage.io/docs/permissions/overview/): architecture and workflow of the Permission Framework.
- [Backstage — Getting Started](https://backstage.io/docs/permissions/getting-started/): enabling the framework, registering a policy module, and checking the allow-all policy.
- [Backstage — Writing a Permission Policy](https://backstage.io/docs/permissions/writing-a-policy/): `ALLOW`, `DENY`, conditional decisions, and Catalog owner conditions.
- [Backstage — Adding a Resource Permission Check](https://backstage.io/docs/permissions/plugin-authors/03-adding-a-resource-permission-check/): resource types, permission rules, resource registry, and conditional enforcement.
- [Backstage — Authorizing Access to Paginated Data](https://backstage.io/docs/permissions/plugin-authors/04-authorizing-access-to-paginated-data/): translating conditions into query filters during pagination.
- [Backstage — Frontend Integration](https://backstage.io/docs/permissions/frontend/): using permissions on the frontend to tailor UI experience.

> **Version note:** Permission APIs, resource registry, condition exports, and Catalog alpha packages may change across Backstage versions. Code examples reflect current Permission Framework documentation; verify packages, types, and backend wiring against the version pinned in your repository before applying.
