# Distinguishing Policy Decisions from Plugin Enforcement in Backstage

## 1. Objectives and Context

A Backstage portal can allow users to view the Software Catalog, create components using Software Templates, register repositories, view Kubernetes information, or call APIs of internal plugins. Every operation must answer two different questions: **is the user allowed to perform this action?** and **which processing point must ensure the action is blocked when not allowed?**

Backstage's Permission Framework separates these two responsibilities:

- **Policy** receives authorization requests and makes decisions centrally.
- **Plugin**, typically on the backend, receives the decision and enforces it at the route, service, or data access layer.

This lesson belongs to the **Authorization** chapter of the `DEVOPS_BACKSTAGE` module. It focuses on the boundary between policy and plugin, how the authorization flow works, the three decision types, backend checks, and handling per-resource permissions.

After this lesson, you will be able to:

1. Distinguish authentication, permission policy, and enforcement.
2. Explain the roles of the plugin, permission backend, and policy in a request.
3. Distinguish `ALLOW`, `DENY`, and `CONDITIONAL` decisions.
4. Understand how a plugin defines permissions and enforces results on the backend.
5. Use `authorize` for basic permissions and `authorizeConditional` for resource-dependent permissions.
6. Understand why hiding buttons or routes on the frontend does not replace backend checks.
7. Design policies based on RBAC/ABAC, ownership, and group membership while keeping data logic inside the plugin that owns the resource.

## 2. Three Concepts: Authentication, Decision, and Enforcement

### 2.1. Authentication Identifies Who Is Calling

Authentication answers **which identity did the request come from?**. In Backstage, the HTTP Auth service can extract credentials from the request. The identity resolver and related services provide the user identity along with membership/ownership information for the policy to use.

For example:

- A user signs in with a corporate account.
- The identity resolver maps that account to a User entity in the Catalog.
- Group membership is placed into ownership claims so the policy can evaluate permissions by group.
- The backend receives the request's credentials and passes them to the Permissions Service.

Successful authentication only confirms identity. It does not prove the user is allowed to delete an entity, create a repository, or read a specific resource.

### 2.2. Policy Decision Determines Whether an Action Is Allowed

The Permission Policy is the central decision function. The framework sends the policy information about the requested permission and the user (if present). The policy can apply RBAC, ABAC, custom rules, or combine data from external systems.

For example:

- Members of the `payments-platform` group are allowed to edit resources belonging to the group.
- Non-owners cannot unregister a Component.
- Only the `platform-admin` group is allowed to create or modify certain entity types.
- Users can only read records they own.

The policy does not need to know how a plugin stores records in PostgreSQL, how an API paginates, or how the database is queried. It describes the **authorization conditions**.

### 2.3. Plugin Enforcement Ensures the Decision Is Obeyed

The plugin owning the routes and data must carry out the decision. A plugin typically:

1. Extracts the request's credentials.
2. Sends the permission to the Permissions Service.
3. Receives the result from the permission backend/policy.
4. Blocks the request if the result is DENY.
5. If the result is CONDITIONAL, applies the condition to the resource or query.
6. Executes business logic only after permissions have been properly checked.

A policy can say “only the owner may update the record,” but the plugin itself knows which table holds the record and what the owner field is named. Therefore, the plugin must translate the condition into a filter or check against real data.

## 3. Decision and Enforcement Architecture

Basic flow:

```mermaid
sequenceDiagram
    actor U as User
    participant F as Frontend
    participant P as Plugin Backend
    participant H as HTTP Auth
    participant S as Permissions Service
    participant B as Permission Backend
    participant Q as Permission Policy
    participant D as Data/Business Service

    U->>F: Perform action
    F->>P: Send HTTP request
    P->>H: Extract credentials
    H-->>P: User credentials
    P->>S: authorize(permission, credentials)
    S->>B: Send decision request
    B->>Q: handle(permission, user)
    Q-->>B: ALLOW / DENY / CONDITIONAL
    B-->>S: Policy decision
    S-->>P: Decision
    alt ALLOW
        P->>D: Execute business logic
        D-->>P: Result
        P-->>F: Success response
    else DENY
        P-->>F: Reject request
    else CONDITIONAL
        P->>D: Apply condition to resource/query
        D-->>P: Filtered result
        P-->>F: Conditional response
    end
```

The roles have clear boundaries:

| Component | Responsibility | Not responsible for other components |
| --- | --- | --- |
| Authentication/HTTP Auth | Identifies credentials and request principal | Does not decide whether a user has permission on each resource |
| Permission Policy | Returns ALLOW, DENY, or CONDITIONAL | Does not directly mutate plugin business data |
| Permission Backend/Framework | Receives requests, invokes policy, returns decision | Does not know the private database schema of every plugin |
| Plugin Backend | Enforces decisions, applies conditions, calls business services | Does not skip policy because the frontend hid a button |
| Plugin Frontend | Shows/hides/disables UI based on permission results | Is not a security boundary for APIs |

### 3.1. A Permission Is a Contract Between Policy and Plugin

A permission represents an action in Backstage. Permissions have unique names, such as `catalog.entity.delete`, `todo.list.create`, or `todo.list.update`. A plugin defines and publishes the permissions it supports; the policy uses these definitions to make decisions.

A plugin should place permission definitions in a shared package (`*-common`) if the policy, backend, and frontend need to reference the same definitions. This organization prevents the policy from depending on the plugin's entire backend implementation.

### 3.2. Centralized Decisions, Plugin-Owned Data

A policy can manage common rules across many plugins, but it should not be forced to understand every data table or internal resource structure. Plugins publish the resource types and rules they understand; the policy combines those rules into conditions. Upon receiving conditions, the plugin performs the appropriate filtering on its data source.

This is what allows Backstage to scale authorization without turning the permission backend into a giant business service.

## 4. Three Types of Policy Decisions

### 4.1. ALLOW — Unconditional Permission

`ALLOW` indicates the request is permitted without needing additional checks on resource attributes. For example, a user has permission to create a support request or access an endpoint not tied to a specific resource.

For basic permissions, a policy typically returns:

```typescript
return { result: AuthorizeResult.ALLOW };
```

The plugin proceeds only when it receives an explicit ALLOW.

### 4.2. DENY — Unconditional Denial

`DENY` indicates the request is not permitted. For example, an organization forbids all users from unregistering entities via a policy, or the user lacks the appropriate role to perform the operation.

```typescript
return { result: AuthorizeResult.DENY };
```

The plugin must halt the request and return an appropriate authorization error, typically `NotAllowedError`. Do not continue running business logic after DENY.

### 4.3. CONDITIONAL — Allow Only If Conditions Hold

`CONDITIONAL` means the policy cannot conclude for a specific resource yet, but it can describe the condition that must be satisfied. The framework sends that condition back to the plugin owning the resource for evaluation.

For example:

- Allow reading a Todo if `todo.author` matches the current User.
- Allow acting on a Catalog entity if the user is the entity's owner.
- Allow accessing a Resource if the entity belongs to a System managed by the user's group.

A condition is built from a **rule** together with the rule's parameters. For example, the `isOwner` rule combined with `userId` forms the condition “the resource must have author equal to userId.”

The policy does not read all records itself to compute the result. The plugin knows the actual resources and can:

- Apply `apply(resource)` to check a single record.
- Translate the condition into a query/filter so the database returns only permitted records.

### 4.4. When to Use Each Type?

| Permission pattern | Appropriate decision | API typically used in plugin |
| --- | --- | --- |
| Action not tied to a specific resource | ALLOW or DENY | `permissions.authorize` |
| Action on a resource that may have conditions | ALLOW, DENY, or CONDITIONAL | `permissions.authorizeConditional` if the plugin needs to handle conditions |
| Creating a resource that does not exist yet | Usually needs ALLOW or DENY | `permissions.authorize` |
| Listing a set of resources by ownership/attributes | Can be CONDITIONAL | `permissions.authorizeConditional` and filter at the data source |

Conditions cannot be applied to a resource that does not yet exist. For example, a permission to create a Catalog entity cannot depend on the owner of the future entity; the policy must return a definitive decision.

## 5. Policy Decides Based on Identity and Rules

### 5.1. What Does the Policy Receive?

A policy implements the `PermissionPolicy` interface. The `handle` method receives a `PolicyQuery` along with an optional `PolicyQueryUser` and returns a `PolicyDecision`.

`PolicyQuery` contains the requested permission. `PolicyQueryUser` carries credentials so the policy can look up user details. If the request is anonymous or lacks a user context, the policy must handle the missing user explicitly.

Example of a simple policy blocking Catalog entity unregister operations:

```typescript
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
    _user?: PolicyQueryUser,
  ): Promise<PolicyDecision> {
    if (request.permission.name === 'catalog.entity.delete') {
      return { result: AuthorizeResult.DENY };
    }

    // Default-deny: only explicitly allowed permissions proceed.
    return { result: AuthorizeResult.DENY };
  }
}
```

This example demonstrates the decision part: the Catalog delete permission is denied, and unhandled permissions are also denied following the default-deny principle. It does not automatically block the API if the Catalog plugin has not integrated permission checks. Production policies must explicitly define allowed permissions and how unrecognized permissions are handled.

### 5.2. Using Group Membership and Ownership Claims

Backstage supports policies based on Users and Groups. The identity resolver must provide group membership when a user signs in so the policy can evaluate permissions by group instead of configuring individuals one by one.

Example of a policy using `UserInfoService` to retrieve `ownershipEntityRefs`:

```typescript
const ownershipRefs = user
  ? (await userInfo.getUserInfo(user.credentials)).ownershipEntityRefs
  : [];
```

These entity references can include the User and Groups that the user owns/belongs to according to Backstage's identity model. The policy can use them when constructing an `isEntityOwner` condition.

Do not infer membership solely from display names or email addresses. Rely on the configured identity resolver and canonical entity references.

### 5.3. RBAC and ABAC Are Policy Choices

The Permission Framework does not force an organization into a single model:

- **RBAC:** decisions based on roles or groups, e.g., `platform-admin`, `catalog-maintainer`.
- **ABAC:** decisions based on user/resource/context attributes, e.g., owner, domain, environment, or classification level.
- **Combined rules:** the `platform-admin` group has broad permissions; service owner groups operate only on entities they own; certain production operations require an additional operations role.

The framework provides the permission and decision mechanisms; the organization is responsible for defining role semantics, attributes, and precedence rules.

## 6. Plugins Define Permissions and Enforce Results

### 6.1. Declaring Permissions in a Shared Package

Example of a Todo plugin with permissions to create, read, and update records:

```typescript
import { createPermission } from '@backstage/plugin-permission-common';

export const TODO_RESOURCE_TYPE = 'todo-item';

export const todoCreatePermission = createPermission({
  name: 'todo.list.create',
  attributes: { action: 'create' },
});

export const todoReadPermission = createPermission({
  name: 'todo.list.read',
  attributes: { action: 'read' },
  resourceType: TODO_RESOURCE_TYPE,
});

export const todoUpdatePermission = createPermission({
  name: 'todo.list.update',
  attributes: { action: 'update' },
  resourceType: TODO_RESOURCE_TYPE,
});

export const todoPermissions = [
  todoCreatePermission,
  todoReadPermission,
  todoUpdatePermission,
];
```

`todoCreatePermission` is not tied to an existing resource. `todoUpdatePermission` declares `resourceType` because the decision may depend on a specific Todo record. The resource type is a plugin-defined name; use it consistently across permissions, rules, and the registry.

### 6.2. Registering Permissions Supported by the Plugin

The backend plugin publishes its permissions via the Permissions Registry so the framework knows which actions and resource types the plugin supports. In the new backend system, the plugin obtains the registry from core services and registers them:

```typescript
import { coreServices } from '@backstage/backend-plugin-api';

env.registerInit({
  deps: {
    permissionsRegistry: coreServices.permissionsRegistry,
  },
  async init({ permissionsRegistry }) {
    // Permission not tied to an existing resource.
    permissionsRegistry.addPermissions([todoCreatePermission]);

    // Resource permissions require a resource reference, rules, and a loader.
    permissionsRegistry.addResourceType({
      resourceRef: todoPermissionResourceRef,
      permissions: [todoReadPermission, todoUpdatePermission],
      rules: Object.values(todoRules),
      getResources: async resourceRefs =>
        Promise.all(resourceRefs.map(getTodo)),
    });
  },
});
```

For resource permissions, `addResourceType` links permissions with a resource reference, the rules supported by the plugin, and a `getResources` function to load records by `resourceRef`. `getTodo` and `todoRules` are plugin-defined examples. If a plugin only has basic permissions, `addPermissions` alone may suffice.

`PermissionsRegistryService` is the new backend system API. Some older Backstage plugins or apps still use `createPermissionIntegrationRouter`; when integrating, check the version and API currently supported by the plugin and follow that version's mechanism.

### 6.3. Enforcing Basic Permissions in a Backend Route

Example endpoint for creating a Todo. The plugin extracts credentials, queries the Permissions Service, and calls the business service only after receiving ALLOW:

```typescript
import { NotAllowedError } from '@backstage/errors';
import { AuthorizeResult } from '@backstage/plugin-permission-common';

router.post('/todos', async (req, res) => {
  const credentials = await httpAuth.credentials(req, {
    allow: ['user'],
  });

  const [decision] = await permissions.authorize(
    [{ permission: todoCreatePermission }],
    { credentials },
  );

  if (decision.result !== AuthorizeResult.ALLOW) {
    throw new NotAllowedError('You are not allowed to create a todo');
  }

  const todo = await todoService.create({
    ...req.body,
    author: userEntityRef,
  });

  res.status(201).json(todo);
});
```

This snippet illustrates code inside a router injected with `httpAuth`, `permissions`, `todoService`, and `userEntityRef`. In a real plugin, validate the payload before writing data and derive the author from the authenticated identity rather than trusting an author value sent by the client.

The decision point sits right before invoking the business service: the write operation runs only after the permission returns ALLOW. If the policy returns DENY or does not return ALLOW, the route stops with an authorization error.

### 6.4. Enforcing Resource Permissions on a Single Record

When updating a specific Todo, the plugin can send `resourceRef` along with the permission:

```typescript
const credentials = await httpAuth.credentials(req, {
  allow: ['user'],
});

const [decision] = await permissions.authorize(
  [{
    permission: todoUpdatePermission,
    resourceRef: todoId,
  }],
  { credentials },
);

if (decision.result !== AuthorizeResult.ALLOW) {
  throw new NotAllowedError('You are not allowed to update this todo');
}

await todoService.update(todoId, validatedChanges);
```

`resourceRef` helps the framework identify the record to which the permission applies. The policy does not receive the record's contents solely from `resourceRef`; when a decision depends on resource attributes, the policy returns CONDITIONAL and the plugin must support condition evaluation.

In an `authorize` flow with `resourceRef`, the framework can use `getResources` and registered rules to evaluate the condition on the record and return a definitive decision to the route. If the plugin wants to handle conditions itself—such as translating conditions into a query to filter large lists—use `authorizeConditional`.

### 6.5. Enforcing CONDITIONAL with Queries/Filters

For listing Todos, do not load all records before filtering if the data source can apply conditions directly. The plugin can use `authorizeConditional`:

```typescript
const decision = (
  await permissions.authorizeConditional(
    [{ permission: todoReadPermission }],
    { credentials },
  )
)[0];

if (decision.result === AuthorizeResult.DENY) {
  throw new NotAllowedError('You are not allowed to read todos');
}

if (decision.result === AuthorizeResult.CONDITIONAL) {
  const filter = transformConditions(decision.conditions);
  res.json(await todoService.getAll({ filter }));
} else {
  res.json(await todoService.getAll());
}
```

`transformConditions` is created from the permission rules registered by the plugin, for example:

```typescript
const transformConditions = createConditionTransformer(
  permissionsRegistry.getPermissionRuleset(todoPermissionResourceRef),
);
```

In this example, `todoService.getAll` accepts a filter and translates it into a database query. If the policy returns CONDITIONAL, the plugin returns only records satisfying the conditions. If the policy returns ALLOW, the plugin can return the entire result set covered by that permission; if DENY, the plugin stops the request.

The data source needs to support logical expressions AND/OR/NOT if complex conditions are to be translated into queries. This approach preserves pagination and avoids loading all data into memory just to check row-level permissions.

### 6.6. Why Must Plugins Own Resource Rules?

A plugin understands its own data structures. For example, the Todo plugin knows the `author` field, the Catalog plugin knows entity owners and annotations, and the Kubernetes plugin knows the corresponding clusters/resources. Therefore, the plugin defines:

- The resource type and corresponding permissions.
- Rules along with their parameter schemas.
- An `apply(resource)` function to evaluate a single resource.
- A `toQuery(params)` function to convert a rule into a filter if querying is supported.
- A `getResources` function so the framework can fetch resources when evaluating by `resourceRef`.

The policy can use conditions published by the plugin without needing to know how the plugin implements its internal database or APIs.

## 7. Frontend Displays Permissions, Backend Protects Data

### 7.1. Hiding or Disabling UI Elements

Frontend plugins can query the permission framework to hide buttons, disable actions, or block application-level routes. Example using `RequirePermission`:

```tsx
import { RequirePermission } from '@backstage/plugin-permission-react';
import { catalogEntityCreatePermission } from
  '@backstage/plugin-catalog-common/alpha';

<RequirePermission permission={catalogEntityCreatePermission}>
  <CatalogImportPage />
</RequirePermission>
```

When the policy returns DENY for the Catalog entity creation permission, the user is not shown the Catalog Import page on this route. Plugins can also hide/disable UI elements themselves based on permission results.

### 7.2. The Frontend Is Not a Security Boundary

Users can call APIs directly using HTTP clients, scripts, or another interface. Therefore:

- Hiding a Delete button does not stop a DELETE request from being sent directly.
- Hiding the Catalog Import page does not automatically protect the entity creation endpoint.
- Checking permissions in React does not replace permission checks in backend routes.
- The backend must re-check permissions on every request, even when the frontend has already checked.

Frontend authorization improves user experience and prevents users from attempting operations that will be rejected. Backend enforcement is the actual protection layer for data and actions.

### 7.3. One Workflow May Require Multiple Checks

A software creation flow from a Software Template may perform multiple operations: running a template, creating a repository, writing files, opening a pull request, and registering an entity in the Catalog. Each plugin/action may require its own permission. Allowing someone to run a template does not implicitly grant permission to write to any SCM repository or register any entity.

Examine each execution point in the workflow and identify the permissions of the corresponding plugin/action.

## 8. Enabling and Wiring the Permission Policy in the Backend

### 8.1. Enabling the Permission Framework

In `app-config.yaml`, enable the permission system:

```yaml
permission:
  enabled: true
```

The backend needs to register the permission backend and a policy module. Example structure:

```typescript
backend.add(import('@backstage/plugin-permission-backend'));
backend.add(
  import('@internal/backstage-plugin-permission-backend-module-custom'),
);
```

The policy module package name depends on the module created in the repository. In the default scaffold, Backstage may include the allow-all policy module:

```typescript
backend.add(
  import('@backstage/plugin-permission-backend-module-allow-all-policy'),
);
```

When using a custom policy, remove the allow-all module from backend registration so the custom policy is actually used. If the allow-all policy remains active, requests it handles will be allowed regardless of the intended custom policy logic.

### 8.2. Verifying the Policy Is Active

Basic configuration steps:

1. Enable `permission.enabled`.
2. Register `@backstage/plugin-permission-backend`.
3. Register the custom permission policy module.
4. Remove the allow-all policy module if the custom policy replaces it.
5. Ensure plugins have registered permissions and backend routes perform authorization.
6. Verify the identity resolver provides appropriate user/group memberships.
7. Start the backend and test one permission resulting in ALLOW, then test DENY.

Having the Permission Framework enabled does not mean every endpoint is automatically protected. Plugins must integrate permission checks for their own actions and resources. If a plugin performs no enforcement, the policy cannot block a route that never sends an authorization request.

## 9. Common Design Mistakes

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Policy returns DENY but API still performs the action | Plugin route does not call Permissions Service or ignores the result | Add backend enforcement before business logic |
| UI hides a button but API is still accessible | Frontend-only protection | Check all backend routes capable of performing the same action |
| Custom policy has no effect | Allow-all policy module is still registered or custom module is not loaded | Check backend registration and policy wiring |
| Legitimate user denied by owner check | Identity resolver does not supply accurate Group membership/ownership claims | Check user entity reference and ownership claims |
| Policy returns CONDITIONAL but list still exposes all records | Plugin ignores conditions in the decision | Apply conditions to resources or queries before returning data |
| Using `authorize` for large list queries and filtering in memory | Loads all data before checking permissions | Use `authorizeConditional` and translate conditions to queries/filters |
| Conditions are not evaluated | Plugin has not registered appropriate resource type/rules/getResources | Register permission registry and rules for the resource type |
| Create permission uses conditions based on a future owner | Resource does not exist yet to evaluate conditions | Use definitive ALLOW/DENY decisions for creation operations |
| Policy defaults to allowing unrecognized permissions | Unintentional fallback ALLOW branch | Design a clear permission matrix and default decision |
| Policy depends on database schemas of multiple plugins | Putting business data logic into the central policy | Let resource-owning plugins define rules and execute queries |

## 10. End-to-End Design and Testing Workflow

When adding authorization to a DevOps plugin, follow this sequence:

1. **List actions:** create, read, update, delete, publish, unregister, or run workflows.
2. **Define permissions:** choose stable names, describe the action and resource type if permission depends on a resource.
3. **Register permissions:** publish permissions and resource rules via Permissions Registry.
4. **Write policy:** decide by user, group, ownership, and resource attributes; handle anonymous users as well.
5. **Add enforcement:** backend routes call Permissions Service before executing business logic.
6. **Handle conditional decisions:** apply conditions to records or translate them into database queries.
7. **Add frontend integration:** hide/disable actions or routes to improve UX.
8. **Test APIs directly:** call endpoints with allowed and denied users, not just via UI clicks.
9. **Test resource boundaries:** test owner, non-owner, group member, anonymous, and non-existent resources.
10. **Check logs and errors:** confirm DENY causes no data changes and CONDITIONAL returns no out-of-scope data.

### Sample Test Matrix

| Scenario | Expected policy decision | Expected backend outcome |
| --- | --- | --- |
| Member of owner group updates a group-owned resource | CONDITIONAL with appropriate owner/group condition | Updates only resources matching the condition |
| User outside the group updates the same resource | CONDITIONAL with non-matching condition, or DENY | Request rejected, data unchanged |
| User reads a list of resources | CONDITIONAL | Returns only permitted resources |
| User creates a new resource with valid permission | ALLOW | Created successfully |
| User lacks permission to create a resource | DENY | No record created |
| Anonymous calls a user-only endpoint | Authentication/authorization denied | Business logic not executed |
| Direct API call when frontend hides a button | Decision still checked on the backend | Cannot bypass enforcement |

## 11. Hands-On Exercise

The `DEVOPS_BACKSTAGE` team has a plugin managing Kubernetes environment creation requests. A request has an owner, namespace, cluster, and status. Rules:

- Members of the `platform` group can create requests.
- Only the owner or members of the operations group can update a request.
- Users can only read requests belonging to their group.
- Only `platform-admin` can delete completed requests.

Tasks:

1. Propose permissions for create, read, update, and delete.
2. Identify which permissions are basic and which are attached to a resource type.
3. Write a policy matrix by group/owner.
4. Point out which decisions can be CONDITIONAL.
5. Describe how the plugin backend checks permissions before calling the Kubernetes provisioning service.
6. Describe how the plugin filters the request list with conditions instead of returning all data.
7. Identify which frontend elements should be hidden/disabled and explain why the backend still needs enforcement.
8. Design at least four test cases covering owner, non-owner, platform-admin, and anonymous.

**Completion criteria:** correctly distinguish decision point from enforcement point, permissions have sensible resource types, policy does not depend on internal data schemas, plugin handles ALLOW/DENY/CONDITIONAL properly, and APIs do not leak unauthorized data.

## Official Reference Documentation

- [Backstage – Permission Framework Concepts](https://backstage.io/docs/permissions/concepts/)
- [Backstage – Permission Framework Overview](https://backstage.io/docs/permissions/overview/)
- [Backstage – Getting Started with Permissions](https://backstage.io/docs/permissions/getting-started/)
- [Backstage – Writing a Permission Policy](https://backstage.io/docs/permissions/writing-a-policy/)
- [Backstage – Permissions Service](https://backstage.io/docs/backend-system/core-services/permissions/)
- [Backstage – Permissions Registry Service](https://backstage.io/docs/next/backend-system/core-services/permissions-registry/)
- [Backstage – Defining Custom Permission Rules](https://backstage.io/docs/permissions/custom-rules/)
- [Backstage – Plugin Author Tutorial: Resource Permission Check](https://backstage.io/docs/next/permissions/plugin-authors/03-adding-a-resource-permission-check/)
- [Backstage – Plugin Author Tutorial: Authorizing Paginated Data](https://backstage.io/docs/next/permissions/plugin-authors/04-authorizing-access-to-paginated-data/)
- [Backstage – Frontend Integration](https://backstage.io/docs/permissions/frontend-integration/)
