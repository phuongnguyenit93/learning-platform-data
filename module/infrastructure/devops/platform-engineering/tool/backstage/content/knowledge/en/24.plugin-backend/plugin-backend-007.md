# Checking Permissions at the Point of Action Enforcement

> **Chapter: Plugin backend.** In **DEVOPS_BACKSTAGE**, backend plugins can provide APIs to view data, create resources, trigger pipelines, or deploy services. Every operation with impact must undergo a permission check at the point where the backend executes it. Hiding a button in the UI, guarding a page route, or authenticating a user at login is not enough to protect endpoints. This lesson walks through integrating the Backstage Permission Framework into backend routes and services, distinguishing basic permissions from resource permissions, handling conditional decisions, verifying identity, and testing the actual execution path of an action.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish authentication, authorization, permission policy, and enforcement.
2. Explain why permissions must be checked on the backend right before side effects.
3. Distinguish basic permissions from resource permissions.
4. Declare permissions in a shared package so frontend, backend, and policies can all use them.
5. Register permissions or resource types with PermissionsRegistryService.
6. Retrieve caller credentials and identity using core services.
7. Use PermissionsService.authorize for operations needing an explicit ALLOW/DENY decision.
8. Use authorizeConditional to filter lists according to policy conditions.
9. Define resource rules with both apply and toQuery.
10. Build custom policies based on groups, owners, or resource attributes.
11. Combine frontend permission checks with backend enforcement.
12. Protect APIs, Scaffolder actions, workers, and service-to-service operations.
13. Record audit logs, handle errors, and test direct call paths.
14. Avoid fail-open bugs, confused deputy issues, race conditions, and multi-tenant data leaks.

## 2. Why Must Permissions Be Checked at the Point of Action Enforcement?

An action in the portal typically passes through several layers:

1. The user sees a button or menu item.
2. The frontend sends a request to the backend.
3. The backend authenticates the caller.
4. The backend checks whether the caller has permission for the action and resource.
5. The backend executes business logic or calls an external system.
6. The backend returns the result and records an audit event.

Authorization must be enforced at step 4, before step 5. This is the boundary where the plugin has complete information about the caller, the permission, the resource, and the impending side effect.

For example: a service owner sees a "Deploy staging" button. The frontend can hide the button from users lacking permission, yet a user can still send a direct POST request to the backend with curl or craft an HTTP request manually. If the backend does not verify permissions, the request can still trigger a deployment.

### 2.1 Decision and Enforcement Are Separate Responsibilities

The Backstage Permission Framework separates two responsibilities:

| Component | Responsibility |
|---|---|
| Permission policy | Decides whether a caller is allowed or denied |
| Plugin backend | Sends authorization requests and enforces the decision |
| Frontend | Shows or hides UI elements to match the decision and improve UX |
| Target API/service | Enforces its own authorization if it has an independent security boundary |

A policy may use RBAC, ABAC, custom logic, or an external authorization provider. The plugin backend must still enforce the outcome. A policy returning DENY that the handler fails to check, or a handler ignoring CONDITIONAL, both create security vulnerabilities.

### 2.2 All Call Paths Must Pass Through the Same Control Point

A backend action can be triggered by:

- A button in the Backstage frontend.
- A direct request to a backend API.
- Another plugin calling the backend plugin.
- A Scaffolder task or custom action.
- A scheduler or background worker.
- A service-to-service integration.
- A CLI or external automation.

Do not assume every request originates from the UI or that every caller is a signed-in human user. The backend must determine the actual credential type and apply the right policy for each principal.

### 2.3 Scope of Examples in DEVOPS_BACKSTAGE

Examples use a service deployment plugin. A developer may view deployments, whereas triggering a deployment is permitted only for resources within their ownership scope and authorized environments.

The same principles apply to retrying CI workflows, creating repositories or services from templates, approving/promoting releases, modifying environment configurations, viewing logs or secret metadata, deleting resources, and executing actions that mutate state in external systems.

## 3. Authentication and Authorization

These two concepts answer different questions.

| Concept | Question | Example |
|---|---|---|
| Authentication | Who sent the request? | User user:default/alex signed in via the identity provider |
| Authorization | What is that caller allowed to do on which resource? | Alex may trigger deployment payments-staging, but may not deploy payments-production |

Authentication establishes a trusted identity/credentials. Authorization uses that identity alongside a permission and resource to decide whether an action is allowed.

A valid access token does not mean the caller is permitted to execute every operation. Similarly, knowing a username or sending ownerRef in a JSON body does not prove the request truly originated from that user.

### 3.1 Extracting Credentials from a Request

In a new backend plugin, use HttpAuthService to retrieve credentials from a request:

```ts
const credentials = await httpAuth.credentials(req, {
  allow: ['user'],
});
```

allow: ['user'] restricts the endpoint to user credentials. If an endpoint is intended for service principals, define which credential types services may use and their corresponding policy. Do not broaden accepted principal types simply to make the current request succeed.

Never manually decode a JWT or read the Authorization header to infer identity yourself. Use Backstage's core auth and identity services.

### 3.2 Getting the User Entity Reference

When you need the user entity ref to compare against an owner or group membership, use UserInfoService with verified credentials:

```ts
const userInfo = await userInfoService.getUserInfo(credentials);
const userEntityRef = userInfo.userEntityRef;
```

Never accept userEntityRef from the request body and treat it as the caller's identity. A client can alter the body to impersonate another user.

### 3.3 Group Membership and the Identity Resolver

Policies often need to know which teams a user belongs to. The Backstage Permission Framework relies on group membership provided by the identity resolver during sign-in.

If group membership is not synchronized or the resolver does not emit the expected claims, team-owner policies can produce incorrect outcomes. Before deploying RBAC/ABAC, verify that the identity provider, user entities, group entities, and membership relations are properly synced.

## 4. How Does the Permission Framework Work?

A permission has a unique name and can describe an action type. A plugin declares the permissions it supports; the integrator defines a policy; and the backend plugin issues authorization requests and enforces the results.

```mermaid
sequenceDiagram
  participant U as User / Client
  participant FE as Backstage Frontend
  participant API as Plugin Backend Route
  participant AUTH as HttpAuthService
  participant P as PermissionsService
  participant POL as Permission Policy
  participant S as Business Service
  U->>FE: Click Trigger Deployment
  FE->>API: POST /deployments/:id/trigger
  API->>AUTH: Extract credentials
  AUTH-->>API: User credentials
  API->>P: authorize(permission, resourceRef)
  P->>POL: Evaluate policy for caller
  POL-->>P: ALLOW / DENY / CONDITIONAL
  P-->>API: Evaluated decision
  alt ALLOW
    API->>S: Execute trigger
    S-->>API: Operation ID
    API-->>FE: Accepted
  else DENY
    API-->>FE: 403 Not Allowed
  end
```

### 4.1 Permission Policy

A policy is a function receiving a permission request and user information, returning one of these decisions:

- ALLOW: permits the action.
- DENY: rejects the action.
- CONDITIONAL: requires evaluating conditions against a specific resource.

Conditional decisions apply only to resource permissions. For basic permissions, policies return ALLOW or DENY.

### 4.2 Plugins Must Enforce Results

The Permission Framework does not automatically guard every route simply because the permission backend is installed. Backend routes must integrate the permission service and verify the decision before invoking business services.

An endpoint without a permission check will still run under the backend's auth policy. Therefore, inventory all routes with side effects and verify that each one enforces authorization.

### 4.3 Configuring the Permission Backend

A Backstage app must install and register the permission backend along with an appropriate policy module. In app configuration, enable the permission framework:

```yaml
permission:
  enabled: true
```

Check the backend entry point to ensure the permission backend and your organization's chosen policy module are registered. Backstage Getting Started illustrates removing the allow-all policy module so a custom policy takes effect.

Never leave an allow-all policy enabled while expecting custom rules to protect production. In custom organizational policies, handle unrecognized permissions as deny-by-default; allow only explicitly defined and handled permissions.

## 5. Basic Permissions and Resource Permissions

Choose the permission type based on whether the decision depends on a specific resource.

| Type | When to Use | Examples |
|---|---|---|
| Basic permission | Decision does not vary by resource | deployment.create, template.create |
| Resource permission | Decision depends on a specific resource | deployment.trigger, deployment.read, deployment.delete |

### 5.1 Basic Permissions

For example, deployment.create: whether a user is allowed to create a new deployment. A policy might allow the Platform Engineers group and deny other groups.

Basic permissions have no resourceType. When checking them, call permissions.authorize with that permission.

### 5.2 Resource Permissions

For example, deployment.trigger: permission depends on the specific deployment, its owner, environment, or resource state.

A resource permission declares a resourceType so the framework knows which resource type the permission applies to. When calling authorize, the backend passes a resourceRef so the framework can load the resource and evaluate conditional rules.

### 5.3 Separating Permissions by Action

Do not lump every operation into a single coarse permission like deployment.manage. Separate read, trigger, promote, and delete permissions so policies can grant granular control:

- deployment.read
- deployment.trigger
- deployment.promote
- deployment.delete

A user may be allowed to view deployment status without being allowed to trigger or promote. Splitting permissions also makes audits and policies clearer.

## 6. Declaring Permissions in a Common Package

Permission definitions should live in a shared package so frontend, backend, and policy modules can import them without depending on backend implementations.

Example plugins/deployment-common/src/permissions.ts:

```ts
import { createPermission } from '@backstage/plugin-permission-common';

export const DEPLOYMENT_RESOURCE_TYPE = 'deployment';

export const deploymentCreatePermission = createPermission({
  name: 'deployment.create',
  attributes: { action: 'create' },
});

export const deploymentReadPermission = createPermission({
  name: 'deployment.read',
  attributes: { action: 'read' },
  resourceType: DEPLOYMENT_RESOURCE_TYPE,
});

export const deploymentTriggerPermission = createPermission({
  name: 'deployment.trigger',
  attributes: { action: 'update' },
  resourceType: DEPLOYMENT_RESOURCE_TYPE,
});

export const deploymentPermissions = [
  deploymentCreatePermission,
  deploymentReadPermission,
  deploymentTriggerPermission,
];
```

Export permission definitions from plugins/deployment-common/src/index.ts:

```ts
export * from './permissions';
```

Permission names must be stable and unique within the Backstage instance. resourceType must be used consistently across permission definitions, resource refs, and the registry.

Do not place permission definitions solely in the backend package. Policy modules and the frontend need to reference permission objects without pulling in server-side code.

## 7. Registering Basic Permissions and Resource Types

The backend plugin needs the permissions and permissionsRegistry core services.

Example plugin initialization structure:

```ts
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';

export const deploymentPlugin = createBackendPlugin({
  pluginId: 'deployment',
  register(env) {
    env.registerInit({
      deps: {
        httpRouter: coreServices.httpRouter,
        httpAuth: coreServices.httpAuth,
        userInfo: coreServices.userInfo,
        permissions: coreServices.permissions,
        permissionsRegistry: coreServices.permissionsRegistry,
        deploymentService: deploymentServiceRef,
      },
      async init({
        httpRouter,
        httpAuth,
        userInfo,
        permissions,
        permissionsRegistry,
        deploymentService,
      }) {
        // Register permissions and resource types here.
      },
    });
  },
});
```

### 7.1 Registering Basic Permissions

Non-resource permissions are registered using addPermissions:

```ts
permissionsRegistry.addPermissions([
  deploymentCreatePermission,
]);
```

### 7.2 Registering Resource Types

Resource permissions are registered together with the resource ref, rules, and a resource loader function:

```ts
permissionsRegistry.addResourceType({
  resourceRef: deploymentResourceRef,
  permissions: [
    deploymentReadPermission,
    deploymentTriggerPermission,
  ],
  rules: Object.values(deploymentRules),
  getResources: async resourceRefs =>
    Promise.all(
      resourceRefs.map(ref => deploymentService.getById(ref)),
    ),
});
```

getResources must return resources in the exact same order as resourceRefs. If a resource does not exist, return undefined at that position. If the data service signals not-found by throwing an exception, convert only that not-found error into undefined; do not swallow database errors or other system failures. The framework uses this function to evaluate conditional decisions on real resources.

Do not register the same permission inconsistently in two ways. Basic permissions use addPermissions; resource permissions are declared via addResourceType.

## 8. Checking a Basic Permission Right Before Execution

Example endpoint for creating a deployment. Because no concrete resource exists before creation, use the basic permission deployment.create.

```ts
import { NotAllowedError, InputError } from '@backstage/errors';
import { AuthorizeResult } from '@backstage/plugin-permission-common';

router.post('/deployments', async (req, res) => {
  const parsed = deploymentCreateSchema.safeParse(req.body);

  if (!parsed.success) {
    throw new InputError('Invalid deployment request');
  }

  const credentials = await httpAuth.credentials(req, {
    allow: ['user'],
  });

  const [decision] = await permissions.authorize(
    [{ permission: deploymentCreatePermission }],
    { credentials },
  );

  if (decision.result !== AuthorizeResult.ALLOW) {
    throw new NotAllowedError('You are not allowed to create deployments');
  }

  const result = await deploymentService.create(parsed.data, {
    credentials,
  });

  res.status(201).json(result);
});
```

The order of operations is deliberate:

1. Validate payload to reject malformed input.
2. Extract caller credentials.
3. Request an authorization decision.
4. Reject if the result is not ALLOW.
5. Only then call the service to create the deployment.

Never execute side effects before checking permissions. Never fall back to ALLOW when the permission service errors or lacks a matching policy.

## 9. Checking a Resource Permission for a Specific Action

When triggering an existing deployment, the decision depends on that resource. The backend passes resourceRef to authorize.

```ts
router.post('/deployments/:deploymentId/trigger', async (req, res) => {
  const credentials = await httpAuth.credentials(req, {
    allow: ['user'],
  });

  const deploymentId = req.params.deploymentId;

  const [decision] = await permissions.authorize(
    [{
      permission: deploymentTriggerPermission,
      resourceRef: deploymentId,
    }],
    { credentials },
  );

  if (decision.result !== AuthorizeResult.ALLOW) {
    throw new NotAllowedError(
      'You are not allowed to trigger this deployment',
    );
  }

  const user = await userInfo.getUserInfo(credentials);

  const result = await deploymentService.trigger(deploymentId, {
    requestedBy: user.userEntityRef,
  });

  res.status(202).json({
    operationId: result.operationId,
    status: 'accepted',
  });
});
```

Here, resourceRef is the deployment identifier the permission framework uses to load the resource via getResources. The policy may return CONDITIONAL; when a resource permission is checked via authorize with a resourceRef, the framework evaluates the conditions on the resource and returns a definitive result to the handler.

Only when the result is ALLOW does the handler call deploymentService.trigger.

### 9.1 Never Accept Caller Identity from the Request Body

Never rely on a payload like this to determine the caller:

```json
{
  "deploymentId": "payments-staging",
  "requestedBy": "user:default/platform-admin"
}
```

A client can freely alter requestedBy. The backend must derive the principal from verified credentials and use that identity for policy evaluation and auditing.

### 9.2 Resources Must Be Checked in the Proper Scope

If a deployment belongs to another tenant or environment, the policy must evaluate against real resource data loaded by the backend. Never trust owner, namespace, or environment fields supplied by the client when making authorization decisions.

If a resource does not exist, return an outcome that avoids leaking sensitive information per your organization's API policy. Never turn a missing-resource error into ALLOW.

## 10. Defining Resource Rules and Conditional Decisions

A resource permission may require a policy such as "only the deployment's owner may trigger it." The plugin provides rules so policies can express conditions without knowing the plugin's database schema.

### 10.1 Declaring a Resource Reference

Example plugins/deployment-backend/src/service/rules.ts:

```ts
import {
  createPermissionResourceRef,
  createPermissionRule,
} from '@backstage/plugin-permission-node';
import * as z from 'zod';

export const deploymentResourceRef =
  createPermissionResourceRef<
    Deployment,
    { ownerRef: string }
  >().with({
    pluginId: 'deployment',
    resourceType: DEPLOYMENT_RESOURCE_TYPE,
  });
```

Deployment is the plugin's resource type. The filter type ownerRef describes the condition that the data layer can translate into a query.

### 10.2 Defining a Rule

```ts
export const isDeploymentOwner = createPermissionRule({
  name: 'IS_DEPLOYMENT_OWNER',
  description: 'Allow only the owner of the deployment',
  resourceRef: deploymentResourceRef,
  paramsSchema: z.object({
    ownerRef: z.string(),
  }),
  apply(resource, { ownerRef }) {
    return resource.ownerRef === ownerRef;
  },
  toQuery({ ownerRef }) {
    return {
      property: 'ownerRef',
      values: [ownerRef],
    };
  },
});

export const deploymentRules = {
  isDeploymentOwner,
};
```

The two parts of a rule have different roles:

- apply evaluates an in-memory loaded resource.
- toQuery translates the same condition into a filter so the data layer can query efficiently.

Both parts must implement equivalent logic. If apply allows a resource while toQuery filters differently, endpoints can return inconsistent data depending on how resources are queried.

### 10.3 Exporting Condition Helpers

To let an organization's policy module construct conditional decisions, export helpers:

```ts
import { createConditionExports } from '@backstage/plugin-permission-node';

const {
  conditions,
  createConditionalDecision,
} = createConditionExports({
  resourceRef: deploymentResourceRef,
  rules: deploymentRules,
});

export const deploymentConditions = conditions;
export const createDeploymentConditionalDecision =
  createConditionalDecision;
```

Re-export these helpers from the backend package or an appropriate node package so policy modules can import them. Never force policy modules to depend on internal data-layer implementations.

## 11. Writing a Policy by Owner or Group

The policy is where an organization decides who can do what. The plugin defines permissions and rules; the policy module decides which conditions apply.

Example policy allowing only deployment owners to trigger:

```ts
import { UserInfoService } from '@backstage/backend-plugin-api';
import {
  AuthorizeResult,
  isPermission,
  PolicyDecision,
} from '@backstage/plugin-permission-common';
import {
  PermissionPolicy,
  PolicyQuery,
  PolicyQueryUser,
} from '@backstage/plugin-permission-node';

export class DeploymentPermissionPolicy implements PermissionPolicy {
  constructor(private readonly userInfo: UserInfoService) {}

  async handle(
    request: PolicyQuery,
    user?: PolicyQueryUser,
  ): Promise<PolicyDecision> {
    if (isPermission(request.permission, deploymentCreatePermission)) {
      return {
        result: user
          ? AuthorizeResult.ALLOW
          : AuthorizeResult.DENY,
      };
    }

    if (isPermission(request.permission, deploymentReadPermission)) {
      return {
        result: user
          ? AuthorizeResult.ALLOW
          : AuthorizeResult.DENY,
      };
    }

    if (isPermission(request.permission, deploymentTriggerPermission)) {
      if (!user) {
        return { result: AuthorizeResult.DENY };
      }

      const userEntityRef = (
        await this.userInfo.getUserInfo(user.credentials)
      ).userEntityRef;

      return createDeploymentConditionalDecision(
        request.permission,
        deploymentConditions.isDeploymentOwner({
          ownerRef: userEntityRef,
        }),
      );
    }

    return {
      result: AuthorizeResult.DENY,
    };
  }
}
```

This is an illustrative policy: authenticated users can view deployments, while triggering is restricted to the owner. The create branch also allows all authenticated users here for clarity; in production, restrict creation by group or platform policy. In real organizations, policies can evaluate group membership, system ownership, environment, deployment windows, or approval state.

### 11.1 Group-Based Policies

If a permission belongs to a group such as group:default/platform-engineers, the identity resolver must supply accurate group membership. The policy can inspect groups before returning ALLOW for basic permissions or constructing conditional decisions for resource permissions.

Avoid hard-coding lists of individual users in policies when permissions are actually team-managed. Use group entities and membership synchronization so staffing changes do not require code edits.

### 11.2 Deny-by-Default

The example policy returns DENY for unrecognized permissions. This prevents accidentally granting new permissions when plugins introduce them in future releases.

If an organization intends certain permissions to be open by default, list each permission and its rationale explicitly. Never use a default ALLOW fallback across all permissions when the backend exposes state-changing endpoints or sensitive data.

## 12. Using authorizeConditional to Filter Resource Lists

For endpoints returning lists of deployments, do not load all records and filter them in memory with a loop when the database can apply the filter.

Use authorizeConditional to receive a conditional decision and translate conditions into a query:

```ts
import {
  createConditionTransformer,
} from '@backstage/plugin-permission-node';

const transformConditions = createConditionTransformer(
  permissionsRegistry.getPermissionRuleset(deploymentResourceRef),
);

router.get('/deployments', async (req, res) => {
  const credentials = await httpAuth.credentials(req, {
    allow: ['user'],
  });

  const [decision] = await permissions.authorizeConditional(
    [{ permission: deploymentReadPermission }],
    { credentials },
  );

  if (decision.result === AuthorizeResult.DENY) {
    throw new NotAllowedError();
  }

  const filter =
    decision.result === AuthorizeResult.CONDITIONAL
      ? transformConditions(decision.conditions)
      : undefined;

  const deployments = await deploymentService.list({ filter });

  res.json(deployments);
});
```

Meaning:

- DENY: reject the entire request.
- CONDITIONAL: transform conditions into a filter and return only matching resources.
- ALLOW: no filter needed from this policy; return the list within the endpoint's permitted scope.

The data layer must combine conditions using logic equivalent to the rules. With paginated data, filtering at the query layer ensures pagination, counts, and sorting accurately reflect only the resources the user is allowed to see.

Never fetch the full list and hide rows only in the frontend. Doing so still sends unauthorized data to the browser.

## 13. Frontend Permission Checks Are for UX Only

The frontend can hide or disable buttons so users know beforehand whether they have permission for an action. Backstage provides usePermission and RequirePermission from @backstage/plugin-permission-react.

Example:

```tsx
import { usePermission } from '@backstage/plugin-permission-react';
import { deploymentTriggerPermission } from '@internal/plugin-deployment-common';

export function TriggerDeploymentButton({
  deploymentId,
  onTrigger,
}: {
  deploymentId: string;
  onTrigger: () => void;
}) {
  const {
    loading: permissionLoading,
    allowed,
  } = usePermission({
    permission: deploymentTriggerPermission,
    resourceRef: deploymentId,
  });

  if (permissionLoading) {
    return null;
  }

  return (
    <Button
      disabled={!allowed}
      onClick={onTrigger}
    >
      Trigger deployment
    </Button>
  );
}
```

Frontend checks reduce failed operations and hide inapplicable controls. The backend must still call the permission service in the executing handler. A user can edit JavaScript, invoke REST endpoints directly, or send requests from another client.

Never treat RequirePermission on a page route or button hiding as a security boundary for backend APIs.

## 14. Protecting Scaffolder Actions and Background Tasks

Not every side effect lives inside an HTTP route called directly by the frontend.

For example, a Software Template may create a repository, register an entity, provision resources, or trigger a deployment. A custom Scaffolder action can call external systems after the task has started running.

### 14.1 Distinguishing Permission to Start a Task vs. Execute Side Effects

Being allowed to open a template or start a Scaffolder task does not automatically mean every action inside that task is allowed for every resource.

For custom actions with side effects, determine:

- Who requested the task?
- Does the action run under a user identity or a service identity?
- Which resource will be modified?
- Which permission governs that operation?
- Can the backend action obtain a trusted caller context?
- If the task runs in the background after the user leaves the portal, which principal will the policy evaluate?

### 14.2 Do Not Trust Inputs Passed by Templates

Template parameters such as owner, environment, requestedBy, or project are user inputs. They are not proof of authorization.

An action must validate inputs, obtain the caller identity from trusted context when available, check permissions against the target resource, and only then call the provider. If the action runs using service credentials, the policy must constrain the service principal to an explicit scope.

### 14.3 Workers and Schedulers

Background jobs may not have a user session. Never grant an arbitrary user's permissions to a worker by reading a user ref from a payload. Use one of these patterns:

- Record the actor who requested the action and store trustworthy audit metadata.
- Use a least-privilege service principal scoped specifically to that task type.
- Check approval state or policies before the worker executes side effects.
- Revoke or cancel tasks if the resource changed state or permissions are no longer valid.

For high-risk operations such as production deployments, you may need to re-verify conditions right before actual execution, even if the task was created earlier.

## 15. Permissions When Calling External Systems

Backstage permissions only control decisions within Backstage. They do not automatically grant permissions in GitHub, Jenkins, Kubernetes, Argo CD, or cloud providers.

For example, Backstage may allow a user to trigger a deployment. The backend might use a service account to call Argo CD. Two layers of control are needed:

1. Backstage policy determines whether the user is allowed to trigger that specific deployment.
2. The Argo CD token/service account is restricted to operating only on the required applications/environments.

If all users share a single admin-level token, the plugin backend can become a confused deputy: a low-privilege user abuses the backend's broad credentials to perform actions beyond their allowed scope.

### 15.1 Using Least-Privilege Credentials

- Separate service accounts by integration or environment.
- Grant only the permissions needed for the operation.
- Scope access to specific namespaces, projects, repositories, or applications.
- Never use production credentials for experimental runs.
- Rotate and revoke credentials periodically.
- Never return tokens or upstream responses containing secrets to the frontend.

### 15.2 Two-Way Authorization

Backstage policy may allow an action, yet the provider may still deny it because credentials expired, policies changed, or a resource was locked. The backend must handle upstream errors and never report success when the operation was not accepted.

Conversely, a broad provider token does not replace Backstage policy. The backend must authorize the caller before using service credentials.

## 16. Error and Status Handling

Outcomes must be clearly distinguished:

| Situation | Typical Handling |
|---|---|
| Missing or invalid credentials | Authentication error, typically HTTP 401 |
| Caller authenticated but received DENY | NotAllowedError, typically returns HTTP 403 |
| Resource does not exist | HTTP 404 per endpoint policy |
| Invalid payload | InputError, typically returns HTTP 400 |
| Permission service unavailable | Fail closed; do not perform side effects |
| External provider rejects request | Return an appropriate upstream error and log correlation ID |
| Operation accepted and running asynchronously | HTTP 202 with operation/task ID |
| Operation completed | Return final status from the service |

Never turn permission service failures into ALLOW just to keep the portal running. For operations with side effects, if an authorization decision cannot be determined, do not execute the action.

Avoid returning overly detailed information about resources the caller is not permitted to view. For instance, policy may dictate not revealing whether a production deployment even exists.

## 17. Auditing and Preventing Race Conditions

Permission checks happen at a specific point in time. A resource can change between the check and the start of the side effect.

For example:

1. A user is allowed to trigger a deployment because they are currently the owner.
2. Ownership of the deployment changes.
3. A worker proceeds to trigger using stale state.

For sensitive actions, consider:

- Reading the resource and checking its version/state before mutating.
- Performing authorization and state updates inside a transaction or appropriate lock.
- Re-checking state right before external side effects.
- Using idempotency keys to avoid duplicate triggers on client retries.
- Minimizing the window between authorize and the side effect.
- Recording actor, resource ref, permission, decision, timestamp, and operation ID.

Audit records must never contain access tokens, API keys, private keys, or raw request bodies holding sensitive data.

## 18. Testing Permissions at the Enforcement Point

Do not test only that a frontend button is disabled. Call the backend route directly to prove authorization is enforced.

### 18.1 Basic Test Matrix

| Caller | Resource | Permission | Expected Result |
|---|---|---|---|
| Owner | Their own staging deployment | trigger | ALLOW |
| Non-owner | Another team's staging deployment | trigger | DENY |
| Platform engineer | Deployment within assigned scope | trigger | ALLOW per policy |
| Developer | Out-of-scope production deployment | trigger | DENY |
| Anonymous caller | Any deployment | trigger | Authentication failure |
| Unscoped service principal | Any deployment | trigger | DENY |
| Owner | Non-existent resource | trigger | Do not execute; return 404 or matching error |
| Any caller | Create new deployment | create | Per basic permission policy |

### 18.2 Testing with Direct HTTP Requests

Using a test-environment user token:

```bash
curl -i -X POST \
  "http://localhost:7007/api/deployment/deployments/payments-staging/trigger" \
  -H "Authorization: Bearer TEST_USER_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{}'
```

Repeat with an owner token, non-owner token, token lacking group membership, request without a token, non-existent resource ref, policy returning DENY, and permission service unavailable.

Never use production tokens in examples or record real tokens in shell history, issues, or logs.

### 18.3 Backend Unit/Integration Testing

Mock HttpAuthService and PermissionsService to test handlers:

- ALLOW: service is called exactly once.
- DENY: service is not called.
- Conditional decision on a resource: framework must yield a definitive result before side effects execute.
- Permission service throws an error: handler does not call the service.
- Invalid caller: no mutation is performed.
- Retried request: idempotency logic prevents unintended duplicate side effects.

Verify audit logs are written for both approvals and denials without containing secrets.

### 18.4 Testing Policies and Conditions

For custom rules:

- apply evaluates accurately against real resources.
- toQuery generates an equivalent filter.
- getResources preserves input order and returns undefined for missing resources.
- Conditional decisions are generated only for resource permissions.
- A user without a valid identity does not receive an empty owner condition that accidentally grants access.

## 19. Common Pitfalls and How to Fix Them

| Symptom | Possible Cause | Resolution |
|---|---|---|
| UI hides button but API still executes | Backend route lacks a permission check | Add authorize right before side effects |
| Policy returns DENY but action still runs | Handler ignores the decision | Enforce checking decision.result before calling service |
| Every user is allowed | Allow-all policy still active or custom policy defaults to ALLOW | Check policy module and enforce deny-by-default |
| Permission not recognized | Not registered with permissionsRegistry | Call addPermissions or addResourceType appropriately |
| Resource permission always returns DENY | Mismatched resource type, resourceRef, or getResources | Align IDs, resource refs, and registry registration |
| Owner is denied | Identity resolver/group membership or owner ref mismatch | Inspect user entity ref and owner field |
| List returns resources outside permission scope | Backend fails to apply conditional filter | Use authorizeConditional and filter at the data layer |
| List is empty even though policy allows | toQuery does not match data layer schema/filter | Compare apply and toQuery logic |
| Permission service errors yet action runs | Handler fails open | Block side effects whenever a valid decision is absent |
| User can spoof owner | Backend trusts ownerRef or requestedBy from body | Derive identity from credentials and load resources on backend |
| Background task uses wrong user permissions | Confusing user principals with service principals | Design clear actor contexts and service policies |
| Upstream accepts overly broad actions | Shared token has admin privileges | Narrow service accounts and verify Backstage policies |
| Retries trigger multiple deployments | Missing idempotency or state checks | Use idempotency keys and state transition guards |
| User accesses URL directly | Protection only on frontend routes/pages | Enforce permissions in backend handlers |
| Audit lacks details | Only logging status without actor/resource/operation ID | Log structured audit records with non-sensitive fields |

## 20. Hands-on Exercise: Protecting the Trigger Deployment Action

### Context

DEVOPS_BACKSTAGE has a deployment plugin displaying Component deployments. The Platform team requires that service owners can trigger staging deployments for resources they own. Other developers may only view status. Production deployments require a dedicated policy and are excluded from default permissions.

### Part A — Define Permissions

1. Create deployment-common/src/permissions.ts.
2. Declare deployment.create, deployment.read, and deployment.trigger.
3. Attach resourceType to read and trigger permissions.
4. Export permission definitions from the common package.

### Part B — Register the Resource Type

1. Create deploymentResourceRef.
2. Implement the isDeploymentOwner rule.
3. Register deploymentTriggerPermission and rules via addResourceType.
4. Implement getResources to load deployments by resource ID.
5. Register basic permission deploymentCreatePermission via addPermissions.

### Part C — Write the Policy

1. Retrieve userEntityRef from UserInfoService.
2. Return a conditional decision for deploymentTriggerPermission.
3. Allow only the resource owner.
4. Return DENY for permissions not handled by the policy.
5. Verify group membership is resolved if the policy evaluates team permissions.

### Part D — Enforce at the Route

1. Create the POST /deployments/:deploymentId/trigger endpoint.
2. Extract credentials using httpAuth.credentials.
3. Call permissions.authorize with the permission and resourceRef.
4. Reject if the result is not ALLOW.
5. Only then call deploymentService.trigger.
6. Extract the actor from trusted credentials for auditing.
7. Return the operation ID and accepted status.

### Part E — Frontend and Testing

1. Use usePermission to disable the button when the user is not allowed.
2. Call the API directly with owner and non-owner tokens.
3. Verify non-owners are rejected by the backend.
4. Test missing tokens and invalid tokens.
5. Test non-existent resources.
6. Simulate permission service failure and verify no deployment is triggered.
7. Check audit logs and idempotency when resending requests.

### Completion Criteria

- Distinguish authentication and authorization.
- Define basic and resource permissions appropriately.
- Register permissions/resource types with the registry.
- Backend extracts credentials from HttpAuthService.
- Backend checks permissions before side effects occur.
- Resource permissions use proper resource refs.
- Conditional rules have equivalent apply and toQuery logic.
- Collection endpoints filter data at the data layer.
- Policy handles unknown permissions as deny-by-default.
- Frontend checks only improve UX.
- Scaffolder/background tasks have clear actor/service identities.
- Provider credentials follow least privilege.
- Auditing, idempotency, and direct API tests are in place.

### Self-Check Questions

1. Why is successful authentication insufficient to allow triggering a deployment?
2. Why does hiding a button fail to protect a backend route?
3. How does a basic permission differ from a resource permission?
4. When do you use authorize vs. authorizeConditional?
5. What is resourceRef used for?
6. Why must getResources return items in the exact order of resource refs?
7. How must apply and toQuery correspond?
8. Who makes policy decisions and who enforces them?
9. Why must requestedBy from a request body never be trusted?
10. When should permissions be re-checked inside a background task?
11. How can a shared service token create a confused deputy?
12. How do you verify in tests that DENY causes no side effects?

## 21. References

- [Backstage — Permissions Overview](https://backstage.io/docs/permissions/overview/)
- [Backstage — Permission Concepts](https://backstage.io/docs/permissions/concepts/)
- [Backstage — Getting Started with Permissions](https://backstage.io/docs/permissions/getting-started/)
- [Backstage — Writing a Permission Policy](https://backstage.io/docs/permissions/writing-a-policy/)
- [Backstage — Integrating with the Permission Framework](https://backstage.io/docs/next/golden-path/plugins/integrations/permissions/)
- [Backstage — Permissions Service](https://backstage.io/docs/backend-system/core-services/permissions/)
- [Backstage — Adding a Basic Permission Check](https://backstage.io/docs/permissions/plugin-authors/02-adding-a-basic-permission-check/)
- [Backstage — Adding a Resource Permission Check](https://backstage.io/docs/permissions/plugin-authors/03-adding-a-resource-permission-check/)
- [Backstage — Authorizing Access to Paginated Data](https://backstage.io/docs/permissions/plugin-authors/04-authorizing-access-to-paginated-data/)
- [Backstage — Frontend Components with Authorization](https://backstage.io/docs/permissions/plugin-authors/05-frontend-authorization/)
- [Backstage — usePermission API](https://backstage.io/api/stable/functions/_backstage_plugin-permission-react.usePermission.html)

> **Version Note:** The Permission Framework, core services, and plugin permission integrations may change across Backstage versions. Consult the API reference and documentation for your exact installed package versions. Route examples and resource rules in this lesson illustrate patterns tailored to a deployment use case; adapt resource types, data layers, and policies to your real system. This lesson focuses on checking permissions at the point of action enforcement and has not yet undergone a dedicated Content QA pass.
