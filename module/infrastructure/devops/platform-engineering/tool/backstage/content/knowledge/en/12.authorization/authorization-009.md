# Verifying Backend Plugin Enforcement and Frontend UI Gating Limits

## 1. Why Check Both Backend and Frontend?

In the **DEVOPS_BACKSTAGE** module, Backstage brings together Software Catalog, Software Templates, TechDocs, and DevOps tools into a single developer portal. Users can view service details, register entities, run templates to create repositories, read documentation, or call plugin APIs. Each action may require a different level of access depending on the user, owning group, and target resource.

A UI hiding a **Create** button or omitting the **Catalog Import** page does not prove the operation is protected. Users can still send HTTP requests directly to the backend using `curl`, Postman, or a script. If the backend route does not check permissions, the request can still succeed even though the button is hidden.

Backstage's Permission Framework separates two responsibilities:

- **Policy decides:** a central policy evaluates the user, permission, and resource, then returns `ALLOW`, `DENY`, or `CONDITIONAL`.
- **Plugin enforces:** the backend plugin must query the Permission Service and apply the decision before reading, creating, editing, or deleting data.

The frontend can use permission decisions to show/hide routes, disable buttons, or explain why a user cannot perform an action. This layer improves UX and reduces wasted actions; the backend must still protect every impactful API.

Lesson objectives:

- Distinguish authentication, authorization, and enforcement.
- Understand Permission, Policy, Resource, Rule, Condition, and Conditional Decision.
- Declare basic/resource permissions for plugins.
- Register permissions via the Permissions Registry.
- Enforce permissions on the backend using `PermissionsService` and `HttpAuthService`.
- Apply conditional decisions to data queries.
- Use `usePermission` and `RequirePermission` to gate the UI.
- Verify routes with direct requests rather than relying solely on the UI.

## 2. Authentication, Authorization, and Enforcement

Three steps are often confused:

| Concept | Question | Example |
| --- | --- | --- |
| Authentication | Who is the caller? | Jane signs in via OIDC and is mapped to `user:default/jane-doe` |
| Authorization | What is that person allowed to do? | Is Jane allowed to create Components in the Catalog? |
| Enforcement | Where is the decision applied? | Catalog backend rejects `POST /entities` when the policy returns `DENY` |

Authentication provides the principal and credentials. Authorization evaluates the principal's permissions. Enforcement is the step where the route/service actually blocks or allows the action.

In the Backstage Permission Framework:

1. The user or client sends a request to the plugin.
2. The backend plugin extracts credentials from the request via the Http Auth Service.
3. The plugin sends a permission request to the Permission Service.
4. The permission backend forwards the request to the active policy.
5. The policy returns a decision.
6. The plugin executes or rejects the action; for conditional decisions, the plugin must apply conditions to the resource/query.

~~~mermaid
sequenceDiagram
    participant U as User / Client
    participant UI as Backstage Frontend
    participant P as Plugin Backend
    participant H as HttpAuth
    participant PS as Permissions Service
    participant PB as Permission Backend
    participant POL as Permission Policy
    participant DB as Plugin Database
    U->>UI: Click Create / Open resource
    UI->>P: HTTP request
    P->>H: credentials(request)
    H-->>P: User/service credentials
    P->>PS: authorize(permission, credentials)
    PS->>PB: Permission query
    PB->>POL: handle(permission, user)
    POL-->>PB: ALLOW / DENY / CONDITIONAL
    PB-->>PS: Decision
    PS-->>P: Decision
    alt ALLOW
        P->>DB: Execute action
        DB-->>P: Result
        P-->>UI: 200 / 201
    else DENY
        P-->>UI: 403 NotAllowedError
    else CONDITIONAL
        P->>DB: Query with permission conditions
        DB-->>P: Authorized resources only
        P-->>UI: Filtered result
    end
~~~

The policy is responsible for making the decision; the plugin is responsible for enforcing that decision. If a plugin has not integrated the Permission Framework or a route skips the authorize step, the policy does not automatically protect that route. <Link ref="turn355763view3" title="Backstage Permission concepts"/> clearly describes the boundary between policy decision and plugin enforcement.

## 3. What Components Make Up the Permission Framework?

| Component | Role | Example |
| --- | --- | --- |
| Permission | Identifies an action to control | `catalog.entity.create`, `todo.create` |
| Policy | Decides whether to allow or deny | Only the Platform group can create entities |
| Principal/User | Subject performing the action | User or service |
| Resource | Object the permission applies to | Catalog entity, Todo item |
| Rule | Condition evaluable on a resource | User is the entity owner |
| Condition | Rule bound with specific parameters | Entity owner belongs to user's Group |
| Decision | Policy result | `ALLOW`, `DENY`, `CONDITIONAL` |
| Permission Service | API backend plugins call to authorize | `coreServices.permissions` |
| Permissions Registry | Where plugins register permissions/resources/rules | `coreServices.permissionsRegistry` |

Policies can implement RBAC (role/group-based), ABAC (attribute-based), ownership relationships, or integrate with external authorization systems. The Permission Framework does not force organizations into a single model; plugins declare actions, and policies decide how access is granted.

### 3.1. Basic Permission

Basic permissions apply to actions that do not need to evaluate a specific resource. For example:

- `todo.create`: create a new Todo.
- `catalog.entity.create`: create a new entity.
- `scaffolder.template.execute`: start executing a template (depending on permissions provided by the plugin).

The result is a definitive decision:

- `ALLOW`: permitted.
- `DENY`: denied.

No conditional decision is needed because there is no specific resource yet to filter.

### 3.2. Resource Permission

Resource permissions apply when access depends on a resource:

- Reading a Catalog entity.
- Editing a Todo created by oneself.
- Deleting a configuration belonging to a System owned by the user.

The policy can return:

- `ALLOW`: permitted on all resources in the request.
- `DENY`: not permitted.
- `CONDITIONAL`: permitted only on resources satisfying the conditions.

For example, a user may only read Todos they created. The policy does not need to load all Todos and filter them itself; it can return the condition `createdBy = currentUser` so the plugin translates it into a database query.

### 3.3. Condition and Rule

A rule defines how to check a resource and how to translate the condition into a data query:

- `apply(resource, params)`: checks a single resource already in memory.
- `toQuery(params)`: converts the same condition into a filter executable by the data layer/database.

Both functions must have logically equivalent results. If `apply` and `toQuery` diverge, the same user could see different outcomes depending on whether the plugin inspects a single object or queries in bulk.

## 4. Declaring Permissions in a Plugin

Place permission definitions in a shared package, such as `plugin-todo-common`, so the backend, frontend, and permission policy all import the same definition. Do not place permissions solely in the backend package if the frontend or policy module also needs to reference them.

Example declaring basic and resource permissions:

~~~ts
// plugins/todo-common/src/permissions.ts
import { createPermission } from '@backstage/plugin-permission-common';

export const TODO_RESOURCE_TYPE = 'todo-item';

export const todoCreatePermission = createPermission({
  name: 'todo.create',
  attributes: { action: 'create' },
});

export const todoReadPermission = createPermission({
  name: 'todo.read',
  attributes: { action: 'read' },
  resourceType: TODO_RESOURCE_TYPE,
});

export const todoPermissions = [
  todoCreatePermission,
  todoReadPermission,
];
~~~

Fields:

- `name` is a unique name, namespaced by plugin to prevent collisions.
- `attributes.action` describes the action type such as `read`, `create`, `update`, or `delete`.
- `resourceType` ties the permission to a specific resource category. Basic permissions omit this field.

Permission definitions form the contract between plugin and policy. When renaming a permission or resource type, update the backend, frontend, policy, and integration configuration accordingly.

## 5. Registering Permissions and Resource Types

Backend plugins register basic permissions via `PermissionsRegistryService.addPermissions`. For resource permissions, plugins register the resource type, permissions, rules, and how to load resources.

Todo resource example:

~~~ts
// plugins/todo-backend/src/service/rules.ts
import {
  createPermissionResourceRef,
  createPermissionRule,
} from '@backstage/plugin-permission-node';
import * as z from 'zod';
import { TODO_RESOURCE_TYPE } from '@internal/plugin-todo-common';
import type { TodoItem } from './services/TodoListService';

export const todoResourceRef = createPermissionResourceRef<
  TodoItem,
  { createdBy: string }
>().with({
  pluginId: 'todo',
  resourceType: TODO_RESOURCE_TYPE,
});

export const isCreator = createPermissionRule({
  name: 'IS_CREATOR',
  description: 'Allow if the todo was created by the current user',
  resourceRef: todoResourceRef,
  paramsSchema: z.object({
    userRef: z.string(),
  }),
  apply(todo, { userRef }) {
    return todo.createdBy === userRef;
  },
  toQuery({ userRef }) {
    return {
      property: 'createdBy',
      values: [userRef],
    };
  },
});

export const rules = { isCreator };
~~~

The `isCreator` rule expresses the condition that the current user is the Todo's creator. `apply` checks a loaded object; `toQuery` supplies the condition so the data layer filters directly.

Plugin registering the resource type:

~~~ts
// plugins/todo-backend/src/plugin.ts
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';
import { todoCreatePermission, todoReadPermission } from
  '@internal/plugin-todo-common';
import { todoResourceRef, rules } from './service/rules';
import { todoListServiceRef } from './services/TodoListService';
import { createRouter } from './service/router';

export const todoPlugin = createBackendPlugin({
  pluginId: 'todo',
  register(env) {
    env.registerInit({
      deps: {
        permissions: coreServices.permissions,
        permissionsRegistry: coreServices.permissionsRegistry,
        httpAuth: coreServices.httpAuth,
        httpRouter: coreServices.httpRouter,
        todoList: todoListServiceRef,
      },
      async init({
        permissions,
        permissionsRegistry,
        httpAuth,
        httpRouter,
        todoList,
      }) {
        permissionsRegistry.addPermissions([
          todoCreatePermission,
        ]);

        permissionsRegistry.addResourceType({
          resourceRef: todoResourceRef,
          permissions: [todoReadPermission],
          rules: Object.values(rules),
          getResources: async resourceRefs =>
            Promise.all(
              resourceRefs.map(ref =>
                todoList.getTodo({ id: ref }).catch(() => undefined),
              ),
            ),
        });

        const router = await createRouter({
          permissions,
          httpAuth,
          todoList,
        });
        httpRouter.use(router);
      },
    });
  },
});
~~~

`getResources` allows the framework to load resources when evaluating a conditional decision on a specific resource. For non-existent resources, return `undefined`. If a plugin does not support resource permissions, only register basic permissions.

## 6. Enforcing Basic Permissions in a Backend Route

For basic permissions, the backend extracts credentials, calls `permissions.authorize`, and executes the action only if the result is `ALLOW`.

~~~ts
import {
  HttpAuthService,
  PermissionsService,
} from '@backstage/backend-plugin-api';
import { NotAllowedError } from '@backstage/errors';
import { AuthorizeResult } from '@backstage/plugin-permission-common';
import Router from 'express-promise-router';
import { todoCreatePermission } from '@internal/plugin-todo-common';
import { todoListServiceRef } from './services/TodoListService';

export async function createRouter({
  httpAuth,
  permissions,
  todoList,
}: {
  httpAuth: HttpAuthService;
  permissions: PermissionsService;
  todoList: typeof todoListServiceRef.T;
}) {
  const router = Router();

  router.post('/todos', async (req, res) => {
    const credentials = await httpAuth.credentials(req, {
      allow: ['user'],
    });

    const [decision] = await permissions.authorize(
      [{ permission: todoCreatePermission }],
      { credentials },
    );

    if (decision.result !== AuthorizeResult.ALLOW) {
      throw new NotAllowedError('You are not permitted to create todos');
    }

    const result = await todoList.createTodo(req.body, { credentials });
    res.status(201).json(result);
  });

  return router;
}
~~~

Order matters:

1. Authenticate the principal from the request.
2. Check permissions.
3. Validate/normalize input data against the plugin's schema.
4. Execute the business operation.
5. Return the result.

In production code, validate the request body before calling the service and never use client-supplied data to assert ownership. If permission is `DENY`, throw `NotAllowedError` or return an appropriate error before creating/modifying/deleting data.

### 6.1. Do Not Skip Enforcement on Secondary Endpoints

A plugin can have multiple paths performing the same action:

| Endpoint | Permission to check |
| --- | --- |
| `POST /todos` | `todo.create` |
| `PUT /todos/:id` | Update permission on the specific Todo |
| `DELETE /todos/:id` | Delete permission on the specific Todo |
| `GET /todos` | Resource read and condition-based filtering |
| `GET /todos/:id` | Resource read on the requested Todo |
| `POST /todos/import` | Dedicated import permission if an import action exists |

Do not protect `POST /todos` while forgetting a bulk import route, admin endpoint, or other internal route that creates the same data. Inventory all routes and operations that can read/write the resource.

## 7. Enforcing Resource Permissions and Conditional Decisions

For resource permissions, use `authorizeConditional`. The result can be `ALLOW`, `DENY`, or `CONDITIONAL`.

Example Todo listing endpoint:

~~~ts
router.get('/todos', async (req, res) => {
  const credentials = await httpAuth.credentials(req, {
    allow: ['user'],
  });

  const [decision] = await permissions.authorizeConditional(
    [{ permission: todoReadPermission }],
    { credentials },
  );

  if (decision.result === AuthorizeResult.DENY) {
    throw new NotAllowedError();
  }

  const todos = await todoList.listTodos(
    decision.result === AuthorizeResult.CONDITIONAL
      ? decision.conditions
      : undefined,
  );

  res.json(todos);
});
~~~

Meaning:

- **DENY:** reject the request.
- **ALLOW:** the policy allows reading the full set of resources managed by the route; no permission condition filtering needed.
- **CONDITIONAL:** the plugin passes `decision.conditions` as a filter to the data layer so only matching resources are returned.

Never handle `CONDITIONAL` by returning the full list and hiding some items on the frontend. The backend must filter data before serializing the response. For large datasets, translate conditions into SQL/query filters to avoid loading every record into memory.

### 7.1. Why Must `apply` and `toQuery` Be Equivalent?

Suppose a rule checks whether a Todo has `createdBy` equal to the current User:

- `apply(todo, params)` checks an individual Todo.
- `toQuery(params)` generates a database filter.

If `apply` allows the owner but `toQuery` filters the wrong column, results on the detail page can differ from results in the list. Write tests using the same dataset for both evaluation paths, covering matching owner, non-owner, non-existent resource, and null values.

### 7.2. Never Turn `DENY` or Errors into `ALLOW`

If the policy backend errors, the permission service does not respond, or a condition is unsupported, the plugin must fail safely. Never use a catch-all like:

~~~ts
try {
  await permissions.authorize(...);
} catch {
  // Never do this:
  return performSensitiveAction();
}
~~~

An authorization error is not a reason to bypass checks. Let the request fail, log appropriately without exposing sensitive data, and return an investigable error.

## 8. Frontend: Hiding or Disabling Actions with `usePermission`

The frontend can query the permission backend to know whether the current user is allowed to perform an action. The `usePermission` hook returns a `loading` state and an `allowed` result.

~~~tsx
import { usePermission } from '@backstage/plugin-permission-react';
import { todoCreatePermission } from '@internal/plugin-todo-common';

function AddTodoButton({ onAdd }: { onAdd: () => void }) {
  const {
    loading,
    allowed,
  } = usePermission({
    permission: todoCreatePermission,
  });

  if (loading) {
    return null;
  }

  return (
    <Button
      disabled={!allowed}
      onClick={onAdd}
    >
      Create Todo
    </Button>
  );
}
~~~

When the policy returns `DENY`, the button is disabled. This helps users understand the action is currently unavailable and avoids firing requests guaranteed to fail.

You can hide a component completely when unauthorized using `RequirePermission`:

~~~tsx
import { RequirePermission } from '@backstage/plugin-permission-react';
import { todoCreatePermission } from '@internal/plugin-todo-common';

function TodoActions() {
  return (
    <RequirePermission
      permission={todoCreatePermission}
      errorPage={<></>}
    >
      <AddTodoButton />
    </RequirePermission>
  );
}
~~~

### 8.1. Protecting App-Level Routes

Some application-level routes do not belong to a single plugin or require hiding the entire page. For example, only users allowed to create entities should see the Catalog Import page:

~~~tsx
import { RequirePermission } from '@backstage/plugin-permission-react';
import { catalogEntityCreatePermission } from
  '@backstage/plugin-catalog-common/alpha';

const routes = (
  <FlatRoutes>
    <Route
      path="/catalog-import"
      element={
        <RequirePermission
          permission={catalogEntityCreatePermission}
        >
          <CatalogImportPage />
        </RequirePermission>
      }
    />
  </FlatRoutes>
);
~~~

Permission import paths may differ depending on plugin version and alpha/stable APIs. Use the permission exports provided by the plugin; do not create your own permission with the same name expecting the backend to recognize it as the same definition.

### 8.2. What Can the Frontend Do?

| UI control | How to use permissions |
| --- | --- |
| Create/Delete button | Disable or hide on `DENY` |
| Menu item | Show only to permitted groups |
| Route | Use `RequirePermission` to block page rendering |
| Sensitive tab | Do not render the tab when user lacks permission |
| Form action | Show reason or instructions for requesting access |
| Resource list | Render backend data already filtered by conditions |

The frontend should not infer permissions purely from Group names, emails, or annotations to decide access. Query the Permission Framework for consistent policy decisions.

## 9. How to Verify a Plugin Actually Enforces Permissions on the Backend

A properly protected plugin has evidence across its definitions, routes, and returned data.

### 9.1. Verify Permission Definitions and Registration

- Permissions have unique names and are exported from a common package.
- Basic permissions are registered via `addPermissions`.
- Resource permissions have resource types, rules, and resource loaders.
- Permission backend is installed and the intended policy is active.
- Plugin backend actually uses `coreServices.permissions` and `coreServices.httpAuth`.

### 9.2. Inspect Each Backend Route

For each route, answer:

1. Which principal types does the route allow: user, service, or both?
2. Are credentials obtained via `httpAuth.credentials` or an equivalent verified check?
3. Which permission is authorized?
4. Does `DENY` halt the request before accessing data or mutating state?
5. Is `CONDITIONAL` applied to the query/data layer?
6. Are there any secondary endpoints, bulk routes, websockets, or action paths that bypass checks?
7. Do permission backend errors fail closed?

### 9.3. Test APIs Directly, Bypassing the UI

Example with a user lacking permission to create a Todo:

~~~bash
curl -i -X POST \
  http://localhost:7007/api/todo/todos \
  -H "Authorization: Bearer <BACKSTAGE_USER_TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{"title":"Unauthorized attempt"}'
~~~

Observations to verify:

- Request must be rejected per policy, typically HTTP 403.
- Database has no new Todo.
- Audit/logs record the denied operation without leaking tokens or sensitive content.

If the UI hides the button yet `curl` still creates the Todo, the backend is not enforcing permissions.

### 9.4. Verify Conditional Queries

Create two users and two Todos:

| User | Todo | Expected result |
| --- | --- | --- |
| Jane | Jane's Todo | Jane can read |
| Jane | Alex's Todo | Jane cannot read |
| Alex | Alex's Todo | Alex can read |
| Alex | Jane's Todo | Alex cannot read |

Call `GET /todos` directly with each user's token. The response must contain only permitted resources; never send all data and rely on the frontend to filter.

## 10. Configuring the Permission Framework and Policy

Backstage includes a permission backend and a permission policy module. Configuration enabling the framework:

~~~yaml
permission:
  enabled: true
~~~

In the backend, the permission backend must be installed:

~~~ts
backend.add(import('@backstage/plugin-permission-backend'));
~~~

The policy module decides allow/deny. Backstage provides an allow-all module for bootstrapping/testing; if that module is installed, every permission may be allowed by that policy. When deploying a custom policy, replace allow-all with your organization's policy module and verify that module is active.

Illustrative policy example:

~~~ts
import {
  AuthorizeResult,
  isPermission,
} from '@backstage/plugin-permission-common';
import {
  PermissionPolicy,
} from '@backstage/plugin-permission-node';
import { todoCreatePermission } from
  '@internal/plugin-todo-common';

export class PlatformPermissionPolicy implements PermissionPolicy {
  async handle(request, user) {
    if (isPermission(request.permission, todoCreatePermission)) {
      const groups = user?.info.ownershipEntityRefs ?? [];
      const canCreate = groups.includes(
        'group:default/team-platform',
      );

      return {
        result: canCreate
          ? AuthorizeResult.ALLOW
          : AuthorizeResult.DENY,
      };
    }

    return { result: AuthorizeResult.DENY };
  }
}
~~~

This example only illustrates RBAC via ownership references. A production policy must cover all installed permissions, resource conditions, service principals, and system operations. Do not use a blanket `ALLOW` branch for unrecognized permissions; if no rule matches, deny by default or apply an explicitly approved decision.

### 10.1. Policies Do Not Automatically Protect Unintegrated Plugins

Even when the permission backend is running and the policy returns `DENY`, a plugin route that never calls the Permission Service can still process requests if it lacks other safeguards. Therefore, verify two independent things:

- The policy module returns the right decision.
- The plugin backend actually calls authorization and enforces the decision.

## 11. Scenarios in DEVOPS_BACKSTAGE

### 11.1. Software Catalog

Example permissions:

- Read entities.
- Create entities or register locations.
- Edit metadata.
- Delete entities or unregister locations.

The Catalog plugin provides dedicated permissions for these operations. Use the permission exports for your Catalog plugin version and verify the corresponding backend routes enforce permissions. Hiding Import or Delete buttons in the UI does not protect endpoints if backend routes skip checks.

### 11.2. Software Templates / Scaffolder

A template can create repositories, configure CI/CD, or provision resources. Checking permissions only on the **Create** button is not enough. Review permissions at each step:

- Is the user allowed to view/run the template?
- Is the user allowed to execute the specific action?
- Do backend actions verify permissions/authorization and credentials?
- Does the target system check privileges of the token/service account?

Template execution can involve multiple permission requests across the workflow. Policies must align with actual actions, and backend plugins/actions must enforce at the point of execution.

### 11.3. TechDocs and Internal Documentation

If documentation contains sensitive internal information, determine whether the plugin serving docs supports permission/resource authorization. Hiding the TechDocs tab on the frontend is insufficient if static content or backend routes remain publicly accessible. Enforce permissions where content is served and in the storage/proxy serving docs.

### 11.4. Internal DevOps Plugins

For a deployment management plugin:

| Action | Suggested permission |
| --- | --- |
| View deployments | `deployment.read` |
| Trigger deployment | `deployment.create` or `deployment.trigger` |
| Cancel deployment | `deployment.cancel` |
| View secret metadata | `deployment.secret.read` |
| Update production configuration | `deployment.config.update` |

These permission names are organization-defined examples. Resource permissions can restrict by environment, System, owner, or project. Production actions must verify principal, permission, approval, and target-system privileges.

## 12. Common Errors and Troubleshooting

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Button is hidden yet API still works | Frontend-only permission checks | Add permission enforcement to backend routes |
| Permissions always `ALLOW` | Allow-all policy is still installed or default policy branch allows | Check policy module and default branch |
| Permissions always `DENY` | Unregistered permission, wrong name, or policy does not recognize it | Check common package, registry, and policy |
| Route does not receive user credentials | HttpAuth does not allow the right principal or request lacks token | Check `httpAuth.credentials` and token |
| Resource list leaks others' data | Conditional decision not applied to query | Pass conditions down to the data layer |
| UI flickers buttons before knowing permissions | Ignoring `loading` state | Do not render or keep temporarily disabled while checking |
| One endpoint is protected, another is not | Only one route was checked | Inventory all routes/actions and check each path |
| Custom rule gives inconsistent results | `apply` and `toQuery` have differing logic | Write tests sharing one case suite for both functions |
| Permission backend errors yet action runs | Code catches errors and continues | Fail closed and do not execute business operations |
| Policy changes yet UI does not update | Frontend caches permissions or stale session/identity | Refresh decisions via API/hooks and check session |
| User is in right group yet still gets `DENY` | Ownership references or Group membership not updated | Check identity resolver, Catalog relations, and token/user info |

## 13. Plugin Protection Verification Checklist

### Backend enforcement

- [ ] Inventory all HTTP routes, actions, background jobs, and impactful operations.
- [ ] Identify permissions for each action.
- [ ] Extract credentials from HttpAuth Service.
- [ ] Call Permissions Service on the backend.
- [ ] `DENY` halts processing before accessing data or mutating state.
- [ ] `CONDITIONAL` is applied to resources or database queries.
- [ ] No secondary endpoints or bulk operations skip checks.
- [ ] Permission backend errors fail closed.
- [ ] Never trust client-supplied user IDs, owners, or Groups without verification.

### Frontend gating

- [ ] Use `usePermission` for buttons/actions needing control.
- [ ] Use `RequirePermission` for routes or UI sections needing hiding.
- [ ] Handle `loading` and error states.
- [ ] Never use frontend visibility as a security boundary.
- [ ] Never embed secrets or authorization decisions into the frontend bundle.

### Testing

- [ ] Test allowed users.
- [ ] Test denied users.
- [ ] Test service principals if endpoints support them.
- [ ] Test direct requests bypassing the UI.
- [ ] Test conditional reads with data from multiple owners.
- [ ] Test permissions on bulk APIs and background execution.
- [ ] Test behavior when the policy backend is unavailable.
- [ ] Verify logs/audits do not leak tokens or sensitive data.

## 14. Guided Practice Exercise

Build a `deployment` plugin for `DEVOPS_BACKSTAGE` allowing viewing and triggering deployments:

1. Create package `deployment-common` and define `deployment.read`, `deployment.trigger`.
2. Register basic permissions via `PermissionsRegistryService`.
3. Use `coreServices.httpAuth` and `coreServices.permissions` in the backend plugin.
4. Protect `GET /deployments` with a resource permission and conditional decision by System/owner.
5. Protect `POST /deployments/:id/trigger` with appropriate basic/resource permissions.
6. Apply conditions to database queries, ensuring deployments from other Systems are not returned.
7. Write a policy allowing the Platform group to trigger staging; only Release Managers can trigger production.
8. Use `usePermission` to disable the Trigger button when unauthorized.
9. Use `RequirePermission` to restrict the deployment admin page.
10. Call the API directly with an unauthorized user's token and verify the backend returns `DENY`.
11. Try stopping the permission backend or breaking the policy in a test environment; verify the operation does not proceed.
12. Verify audit logs record principal, permission, resource, and result without logging tokens.

**Expected outcome:** learners can verify whether a Backstage plugin truly enforces permissions on the backend rather than merely hiding UI actions; know how to declare permissions, integrate Permission Service, handle conditional decisions, and verify via direct requests.

## References

- [Backstage – Permissions Overview](https://backstage.io/docs/permissions/overview/)
- [Backstage – Permission Concepts](https://backstage.io/docs/permissions/concepts/)
- [Backstage – Getting Started with Permissions](https://backstage.io/docs/permissions/getting-started/)
- [Backstage – Integrating Plugins with the Permission Framework](https://backstage.io/docs/next/golden-path/plugins/integrations/permissions/)
- [Backstage – Permissions Service](https://backstage.io/docs/backend-system/core-services/permissions/)
- [Backstage – Frontend Integration](https://backstage.io/docs/permissions/frontend-integration/)
- [Backstage – Frontend Components with Authorization](https://backstage.io/docs/permissions/plugin-authors/05-frontend-authorization/)
- [Backstage – Defining Custom Permission Rules](https://backstage.io/docs/permissions/custom-rules/)
