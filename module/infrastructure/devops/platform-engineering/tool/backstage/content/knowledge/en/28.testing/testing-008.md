# Testing Policies for Allow, Deny, and Conditional Cases

> **Chapter: Testing.** In **DEVOPS_BACKSTAGE**, a permission policy may allow creating a deployment, deny operations from users outside the Platform team, or return a condition so only owners can trigger deployments on their own resources. A test that only invokes `PermissionPolicy.handle` does not prove the plugin enforces the API; a test that only calls a route with a mocked `ALLOW` does not prove the policy makes the right decision. This lesson constructs a testing strategy spanning policies, resource rules, the Permission Framework, and backend routes across `ALLOW`, `DENY`, and `CONDITIONAL` cases.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish policy decisions from backend plugin enforcement.
2. Explain the meanings of `ALLOW`, `DENY`, and `CONDITIONAL`.
3. Understand the inputs and return values of `PermissionPolicy.handle`.
4. Write unit tests for policies by user, group, and permission.
5. Test anonymous callers, unrecognized permissions, and identity lookup failures.
6. Test resource rules using `apply` and `toQuery`.
7. Verify conditional decisions bind the right plugin and resource type.
8. Distinguish `PermissionsService.authorize` from `authorizeConditional`.
9. Test `getResources`, missing resources, and resource ordering.
10. Use `mockServices.permissions`, `mockCredentials`, and `startTestBackend`.
11. Test routes to guarantee `DENY` causes zero side effects.
12. Test collection queries to prevent leaking unauthorized resources.
13. Build integration tests confirming the real policy module is loaded.
14. Design a test matrix and wire security cases into CI.

## 2. Three Decisions and Their Meanings

The Backstage Permission Framework has three primary policy outcomes:

| Outcome | Meaning | How Plugins Handle It |
|---|---|---|
| `ALLOW` | Policy permits the action | May proceed if other business checks also pass |
| `DENY` | Policy rejects the action | Block request; execute no side effects |
| `CONDITIONAL` | Policy permits if conditions on the resource hold | Plugin must evaluate conditions on resources or translate them into query filters |

`CONDITIONAL` applies only to resource permissions. Basic permissions do not target a specific resource, so policies must return `ALLOW` or `DENY`.

### 2.1 Policy Decisions Are Not Enforcement

The permission policy decides who is permitted to do what. The backend plugin is responsible for enforcing that decision at the route or service executing the action.

For example:

- Policy returns `DENY` for `deployment.trigger`.
- Route calls `permissions.authorize`.
- Permission service returns the final decision.
- Route throws `NotAllowedError` and never calls `deploymentService.trigger`.

If the route ignores the decision, an accurate policy still fails to protect the action. If a route is tested using a mocked `ALLOW` while the real policy always returns `ALLOW`, that route test still does not prove the policy is secure.

### 2.2 `CONDITIONAL` Does Not Mean Unconditional `ALLOW`

Suppose the policy returns the condition `isDeploymentOwner(ownerRefs)`. This means a resource is permitted only if its `ownerRef` matches one of the caller's owner claims.

The plugin must apply the rule to real resources or translate the condition into a database filter. If a handler receives `CONDITIONAL` and returns the entire list anyway, the system leaks data.

## 3. Understanding the `PermissionPolicy` Contract

`PermissionPolicy` exposes the method:

```ts
handle(
  request: PolicyQuery,
  user?: PolicyQueryUser,
): Promise<PolicyDecision>;
```

`PolicyQuery` carries the permission to authorize. It does not contain a specific `resourceRef`. Loading resources and evaluating rules belong to the plugin and the Permission Framework.

`PolicyQueryUser` may be absent, such as for an anonymous principal. In the current API, the user context contains `credentials` and `info`; `info` is deprecated. When retrieving user entity refs or group ownership claims, prefer calling `UserInfoService.getUserInfo(user.credentials)` using the credentials.

### 3.1 What a Policy Needs to Check

- Is the permission object one that the policy handles?
- Is a caller present?
- Does the user belong to the required group or own the entity?
- Is the permission basic or a resource permission?
- Does the policy return a conditional decision for the right resource type?
- How are unrecognized permissions handled?
- Does the policy fail closed if identity lookup fails?

### 3.2 What a Policy Does Not Do Automatically

Policies do not automatically fetch resources from databases or perform mutations. For conditional permissions, the policy merely describes the condition. The plugin must register its resource type, rules, and `getResources`, and enforce decisions inside routes.

## 4. Building a Test Example for DEVOPS_BACKSTAGE

Consider a `deployment` plugin with two permissions:

- `deployment.create`: basic permission; only `group:default/platform-engineers` may create deployments.
- `deployment.trigger`: resource permission; only a deployment's owner may trigger it.

The resource has a simple shape:

```ts
export interface Deployment {
  id: string;
  entityRef: string;
  ownerRef: string;
  environment: 'development' | 'staging' | 'production';
}
```

Permission definitions exported from the common package:

```ts
import { createPermission } from '@backstage/plugin-permission-common';

export const DEPLOYMENT_RESOURCE_TYPE = 'deployment';

export const deploymentCreatePermission = createPermission({
  name: 'deployment.create',
  attributes: { action: 'create' },
});

export const deploymentTriggerPermission = createPermission({
  name: 'deployment.trigger',
  attributes: { action: 'update' },
  resourceType: DEPLOYMENT_RESOURCE_TYPE,
});
```

This example uses group ownership claims placed into the Backstage user context by the identity resolver. In production, verify the resolver emits accurate user entity refs and ownership refs.

## 5. Writing a Policy Covering `ALLOW`, `DENY`, and `CONDITIONAL`

The owner rule accepts the caller's list of ownership refs. A resource is permitted if its `ownerRef` matches one of those refs.

### 5.1 Resource Rule

```ts
import {
  createPermissionResourceRef,
  createPermissionRule,
} from '@backstage/plugin-permission-node';
import * as z from 'zod';

export const deploymentResourceRef =
  createPermissionResourceRef<
    Deployment,
    { ownerRefs: string[] }
  >().with({
    pluginId: 'deployment',
    resourceType: DEPLOYMENT_RESOURCE_TYPE,
  });

export const isDeploymentOwner = createPermissionRule({
  name: 'IS_DEPLOYMENT_OWNER',
  description: 'Allow owners of a deployment to trigger it',
  resourceRef: deploymentResourceRef,
  paramsSchema: z.object({
    ownerRefs: z.array(z.string()),
  }),
  apply(resource, { ownerRefs }) {
    return ownerRefs.includes(resource.ownerRef);
  },
  toQuery({ ownerRefs }) {
    return {
      property: 'ownerRef',
      values: ownerRefs,
    };
  },
});

export const deploymentRules = {
  isDeploymentOwner,
};
```

`apply` evaluates a loaded resource in memory. `toQuery` translates the same condition into a data-layer query filter. Both evaluation paths must have equivalent logic.

### 5.2 Exporting Condition Helpers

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

The policy module uses these two helpers to build conditional decisions bound to the exact `pluginId` and `resourceType`.

### 5.3 Policy Implementation

```ts
import type { UserInfoService } from '@backstage/backend-plugin-api';
import {
  AuthorizeResult,
  isPermission,
} from '@backstage/plugin-permission-common';
import type { PolicyDecision } from '@backstage/plugin-permission-common';
import type {
  PermissionPolicy,
  PolicyQuery,
  PolicyQueryUser,
} from '@backstage/plugin-permission-node';
import {
  deploymentCreatePermission,
  deploymentTriggerPermission,
} from '@internal/plugin-deployment-common';
import {
  createDeploymentConditionalDecision,
  deploymentConditions,
} from '@internal/plugin-deployment-backend';

const PLATFORM_GROUP = 'group:default/platform-engineers';

export class DeploymentPermissionPolicy implements PermissionPolicy {
  constructor(private readonly userInfo: UserInfoService) {}

  async handle(
    request: PolicyQuery,
    user?: PolicyQueryUser,
  ): Promise<PolicyDecision> {
    if (isPermission(request.permission, deploymentCreatePermission)) {
      if (!user) {
        return { result: AuthorizeResult.DENY };
      }

      const { ownershipEntityRefs } =
        await this.userInfo.getUserInfo(user.credentials);

      return {
        result: ownershipEntityRefs.includes(PLATFORM_GROUP)
          ? AuthorizeResult.ALLOW
          : AuthorizeResult.DENY,
      };
    }

    if (isPermission(request.permission, deploymentTriggerPermission)) {
      if (!user) {
        return { result: AuthorizeResult.DENY };
      }

      const { ownershipEntityRefs } =
        await this.userInfo.getUserInfo(user.credentials);

      return createDeploymentConditionalDecision(
        request.permission,
        deploymentConditions.isDeploymentOwner({
          ownerRefs: ownershipEntityRefs,
        }),
      );
    }

    return { result: AuthorizeResult.DENY };
  }
}
```

In this example:

- `deployment.create` returns `ALLOW` for Platform Engineers and `DENY` for all other callers.
- `deployment.trigger` returns `DENY` when no user is present; otherwise it returns `CONDITIONAL`.
- Permissions unrecognized by the policy return `DENY`.
- If `UserInfoService` fails, the policy does not fall back to `ALLOW`.

### 5.4 Why Use `isPermission`?

`isPermission` both matches the permission object and narrows its TypeScript type. This is critical when calling `createDeploymentConditionalDecision`, since the helper accepts only resource permissions compatible with the resource type.

## 6. Establishing a Permission Test Pyramid

Structure tests into layers where each layer answers a distinct question:

```mermaid
flowchart TD
  UNIT["Unit: PermissionPolicy.handle"] --> RULE["Unit: apply / toQuery"]
  RULE --> SERVICE["Framework: authorize / authorizeConditional"]
  SERVICE --> ROUTE["Backend route: side effect enforcement"]
  ROUTE --> FULL["Integration: permission backend + policy module"]
  FULL --> E2E["E2E: user identity and real portal flow"]
```

| Test Layer | Question Answered | Tools |
|---|---|---|
| Policy unit | Does the policy return the right decision per permission and user? | Jest, `mockCredentials`, `mockServices.userInfo` |
| Rule unit | Does the rule match resources and query filters accurately? | Jest |
| Framework/service | Are conditions evaluated cleanly on resources? | Permission service or Permission Framework test harness |
| Backend route | Does `DENY` block side effects? | `startTestBackend`, `supertest`, `mockServices.permissions` |
| Full integration | Are policy module, permission registry, and backend wired properly? | Test backend with Permission Framework |
| E2E | Do real users see and execute allowed actions in the portal? | Browser E2E |

Never use one layer to replace all the others.

## 7. Unit Testing `ALLOW` and `DENY`

### 7.1 Preparing Test Users and Policy

Use `mockCredentials` and `mockServices.userInfo` instead of inventing ad-hoc mock credentials:

```ts
import {
  mockCredentials,
  mockServices,
} from '@backstage/backend-test-utils';
import {
  AuthorizeResult,
} from '@backstage/plugin-permission-common';
import { createPermission } from '@backstage/plugin-permission-common';
import type {
  PolicyQuery,
  PolicyQueryUser,
} from '@backstage/plugin-permission-node';

const alexCredentials = mockCredentials.user();

const alexPolicyUser: PolicyQueryUser = {
  credentials: alexCredentials,
  info: {
    userEntityRef: 'user:default/alex',
    ownershipEntityRefs: [
      'user:default/alex',
      'group:default/platform-engineers',
    ],
  },
};

const platformUserInfo = mockServices.userInfo({
  userEntityRef: 'user:default/alex',
  ownershipEntityRefs: [
    'user:default/alex',
    'group:default/platform-engineers',
  ],
});

const platformPolicy = new DeploymentPermissionPolicy(platformUserInfo);
```

`info` exists in the fixture to satisfy the `PolicyQueryUser` type in certain versions; the example policy resolves ownership claims via `UserInfoService` from `credentials`. Check the current types of your installed packages if Backstage updates this contract.

### 7.2 `ALLOW` for Platform Engineers

```ts
it('allows Platform Engineers to create deployments', async () => {
  const request: PolicyQuery = {
    permission: deploymentCreatePermission,
  };

  await expect(
    platformPolicy.handle(request, alexPolicyUser),
  ).resolves.toEqual({
    result: AuthorizeResult.ALLOW,
  });
});
```

This test proves the policy recognizes the permission and inspects the caller's ownership claims to allow the action.

### 7.3 `DENY` for Developers Outside Platform

```ts
it('denies deployment creation to users outside Platform', async () => {
  const userInfo = mockServices.userInfo({
    userEntityRef: 'user:default/sam',
    ownershipEntityRefs: ['user:default/sam'],
  });

  const policy = new DeploymentPermissionPolicy(userInfo);

  const user: PolicyQueryUser = {
    credentials: mockCredentials.user(),
    info: {
      userEntityRef: 'user:default/sam',
      ownershipEntityRefs: ['user:default/sam'],
    },
  };

  await expect(
    policy.handle(
      { permission: deploymentCreatePermission },
      user,
    ),
  ).resolves.toEqual({
    result: AuthorizeResult.DENY,
  });
});
```

### 7.4 `DENY` for Anonymous Callers

```ts
it('denies deployment creation without a user identity', async () => {
  await expect(
    platformPolicy.handle(
      { permission: deploymentCreatePermission },
      undefined,
    ),
  ).resolves.toEqual({
    result: AuthorizeResult.DENY,
  });
});
```

Never assume a user is always present. Policies must define explicit behavior for anonymous principals.

### 7.5 `DENY` for Unrecognized Permissions

```ts
it('denies permissions that the policy does not handle', async () => {
  const unknownPermission = createPermission({
    name: 'deployment.admin',
    attributes: { action: 'update' },
  });

  await expect(
    platformPolicy.handle(
      { permission: unknownPermission },
      alexPolicyUser,
    ),
  ).resolves.toEqual({
    result: AuthorizeResult.DENY,
  });
});
```

Testing unknown permissions catches dangerous `ALLOW` fallbacks. When plugins introduce new permissions, policies must not accidentally grant them to everyone.

## 8. Unit Testing `CONDITIONAL`

### 8.1 Checking That the Policy Emits a Conditional Decision

`CONDITIONAL` is a policy outcome, not yet proof that the caller can trigger a specific deployment.

```ts
it('returns an owner condition for deployment trigger', async () => {
  const decision = await platformPolicy.handle(
    { permission: deploymentTriggerPermission },
    alexPolicyUser,
  );

  expect(decision).toMatchObject({
    result: AuthorizeResult.CONDITIONAL,
    pluginId: 'deployment',
    resourceType: DEPLOYMENT_RESOURCE_TYPE,
  });
});
```

Do not assert only `result`. Assert `pluginId` and `resourceType` as well to catch conditions emitted for the wrong resource type.

### 8.2 Checking Conditions Built from Ownership Claims

Create another policy user belonging only to a different team. The policy must build conditions from claims returned by `UserInfoService`, never trusting a group field supplied by the client.

You can test the rule directly at the next layer. Avoid coupling tests to serialized internal structures of `PermissionCriteria` when the public contract only requires `result`, `pluginId`, `resourceType`, and compatible `conditions`.

### 8.3 `DENY` When No User Is Present

```ts
it('does not create an empty owner condition for anonymous callers', async () => {
  const decision = await platformPolicy.handle(
    { permission: deploymentTriggerPermission },
    undefined,
  );

  expect(decision).toEqual({
    result: AuthorizeResult.DENY,
  });
});
```

Never emit a conditional rule with an empty owner list for anonymous users and rely on the data layer to guess behavior. Returning `DENY` immediately when no valid principal exists is clearer and easier to test.

## 9. Testing Identity Failures and Fail-Closed Behavior

A policy may need to call `UserInfoService` or an external membership service. If that service fails, tests must verify the policy does not open access by default.

```ts
it('does not allow when user information lookup fails', async () => {
  const userInfo = mockServices.userInfo.mock({
    getUserInfo: jest.fn().mockRejectedValue(
      new Error('identity service unavailable'),
    ),
  });

  const policy = new DeploymentPermissionPolicy(userInfo);

  await expect(
    policy.handle(
      { permission: deploymentCreatePermission },
      alexPolicyUser,
    ),
  ).rejects.toThrow('identity service unavailable');
});
```

Errors can be normalized per the policy module's conventions, but never catch errors and return `ALLOW` to keep the system running.

Add dedicated tests for:

- Credentials that are not a user principal.
- `UserInfo` lookup timeouts.
- Users removed from the Catalog or un-synced group memberships.
- Empty ownership claims.
- Identity resolvers returning claims in the wrong namespace.
- Inconsistent user entity refs and ownership refs.

## 10. Testing Resource Rules with `apply` and `toQuery`

Rules are where conditions are evaluated against data. Test both the in-memory and database-query paths.

### 10.1 Testing `apply` for Owners and Non-Owners

```ts
describe('isDeploymentOwner rule', () => {
  const deployment: Deployment = {
    id: 'payments-staging',
    entityRef: 'component:default/payments-api',
    ownerRef: 'group:default/platform-engineers',
    environment: 'staging',
  };

  it('matches a resource owned by one of the caller claims', () => {
    expect(
      isDeploymentOwner.apply(deployment, {
        ownerRefs: [
          'user:default/alex',
          'group:default/platform-engineers',
        ],
      }),
    ).toBe(true);
  });

  it('rejects a resource outside the caller ownership claims', () => {
    expect(
      isDeploymentOwner.apply(deployment, {
        ownerRefs: ['user:default/sam'],
      }),
    ).toBe(false);
  });
});
```

### 10.2 Testing `toQuery`

```ts
it('translates the owner condition into a database filter', () => {
  expect(
    isDeploymentOwner.toQuery({
      ownerRefs: [
        'user:default/alex',
        'group:default/platform-engineers',
      ],
    }),
  ).toEqual({
    property: 'ownerRef',
    values: [
      'user:default/alex',
      'group:default/platform-engineers',
    ],
  });
});
```

### 10.3 Testing Equivalence

Given a fixture dataset of deployments, evaluate the same set of owner refs via:

1. `apply` on each deployment.
2. `toQuery` inside the repository/data layer.
3. Compare the sets of IDs returned by both approaches.

For example, if `apply` permits only deployments owned by Platform, the query filter must return that exact same subset. If both paths diverge, users see inconsistent results depending on whether an endpoint loads a resource directly or queries the database.

Edge cases to verify:

- Empty `ownerRefs`.
- Resources lacking `ownerRef`.
- Owner is a user entity.
- Owner is a group entity.
- Multiple ownership claims.
- Consistent canonicalization of entity refs.
- Resources belonging to another tenant or namespace.

## 11. Testing `getResources` and Resource Registration

Plugins register resource types via `permissionsRegistry.addResourceType`. The framework calls `getResources` to load resources when evaluating conditional decisions.

### 11.1 Checking Resource Ref Ordering

If a request supplies three refs, `getResources` must return three items in the same order. Missing resources must produce `undefined` at their corresponding positions.

Extract resource-loading callbacks into a helper so ordering and not-found handling can be unit-tested independently:

```ts
import { NotFoundError } from '@backstage/errors';

async function loadResourcesInOrder(
  resourceRefs: string[],
  getById: (ref: string) => Promise<Deployment>,
): Promise<Array<Deployment | undefined>> {
  return Promise.all(
    resourceRefs.map(async ref => {
      try {
        return await getById(ref);
      } catch (error) {
        if (error instanceof NotFoundError) {
          return undefined;
        }
        throw error;
      }
    }),
  );
}
```

```ts
it('loads resources in the same order as requested', async () => {
  const resourceRefs = [
    'payments-staging',
    'orders-staging',
    'missing-deployment',
  ];

  const getById = jest.fn()
    .mockResolvedValueOnce({ id: 'payments-staging' })
    .mockResolvedValueOnce({ id: 'orders-staging' })
    .mockRejectedValueOnce(new NotFoundError('Missing deployment'));

  const result = await loadResourcesInOrder(resourceRefs, getById);

  expect(result).toEqual([
    expect.objectContaining({ id: 'payments-staging' }),
    expect.objectContaining({ id: 'orders-staging' }),
    undefined,
  ]);
  expect(getById.mock.calls.map(([ref]) => ref)).toEqual(resourceRefs);
});
```

Convert only `NotFoundError` into `undefined`. Never swallow database errors, timeouts, or system failures as missing resources, as doing so can distort authorization outcomes.

### 11.2 Verifying Resource Type and Rule Registration

In plugin integration tests, verify:

- The resource ref has the right `pluginId`.
- `resourceType` matches the permission definition.
- `deploymentTriggerPermission` is registered.
- `isDeploymentOwner` is included in the ruleset.
- `getResources` returns accurate data to the framework.

Registering the wrong resource type can cause conditional decisions not to be applied by the expected plugin.

## 12. Distinguishing `authorize` and `authorizeConditional` in Tests

These two APIs serve distinct use cases.

| API | Input | Result | Used to Test |
|---|---|---|---|
| `authorize` | Permission; resource permissions may include `resourceRef` | Final decision `ALLOW`/`DENY` | A single action on a specific resource |
| `authorizeConditional` | Resource permission for a query or set of resources | `ALLOW`, `DENY`, or `CONDITIONAL` | Collection endpoints and database filtering |

### 12.1 `authorize` for a Single Resource

When calling `authorize` with `resourceRef`, the framework loads the resource and evaluates conditional rules to return a final decision to the handler.

Minimum tests:

- Owner of `payments-staging` receives `ALLOW`.
- Non-owner receives `DENY`.
- Non-existent resources cannot be mutated.
- Production resources still obey environment-specific conditions if policy requires them.

### 12.2 `authorizeConditional` for Collections

When an endpoint returns multiple deployments, the policy may return `CONDITIONAL`. The handler must translate conditions into a data-layer filter.

Tests must prove:

- Callers receive the right conditions.
- The query layer returns only permitted deployments.
- `totalItems` reflects the permitted dataset.
- Pagination neither skips nor leaks unauthorized resources.
- Sorting does not leak data via metadata or counts.
- Callers receiving `ALLOW` are handled per endpoint policy.
- Callers receiving `DENY` receive no list.

Do not stop at asserting `decision.result === CONDITIONAL`; assert the final data returned by the API.

## 13. Testing Routes with `mockServices.permissions`

`@backstage/backend-test-utils` provides `mockServices.permissions` with multiple forms:

- `mockServices.permissions({ result: 'ALLOW' })` or `DENY` creates a functional mock returning a uniform decision.
- `mockServices.permissions.mock({...})` creates a Jest mock to stub individual calls and assert interactions.
- `mockServices.permissions.factory({...})` supplies a service factory for `startTestBackend`.

Use mock services to test route enforcement. Note: the mock permission service does not run the real policy, so it does not replace policy unit tests.

### 13.1 `DENY` Must Block Side Effects

Example backend route test:

```ts
import {
  mockCredentials,
  mockServices,
  startTestBackend,
} from '@backstage/backend-test-utils';
import { AuthorizeResult } from '@backstage/plugin-permission-common';
import request from 'supertest';

it('does not trigger a deployment when authorization denies', async () => {
  const permissions = mockServices.permissions.mock({
    authorize: jest.fn().mockResolvedValue([
      { result: AuthorizeResult.DENY },
    ]),
  });

  const deploymentService = createMockDeploymentService();

  const { server } = await startTestBackend({
    features: [
      deploymentPlugin(),
      permissions,
      mockServices.httpAuth.factory({
        defaultCredentials: mockCredentials.user(),
      }),
      testDeploymentServiceFactory(deploymentService),
    ],
  });

  const response = await request(server)
    .post('/api/deployment/deployments/payments-staging/trigger')
    .send({});

  expect(response.status).toBe(403);
  expect(deploymentService.trigger).not.toHaveBeenCalled();
});
```

`createMockDeploymentService` and `testDeploymentServiceFactory` represent the test double/factory for the plugin's service. Replace them with your package's actual service ref and factory.

### 13.2 Only `ALLOW` May Invoke the Service

```ts
it('triggers a deployment after authorization allows', async () => {
  const permissions = mockServices.permissions.mock({
    authorize: jest.fn().mockResolvedValue([
      { result: AuthorizeResult.ALLOW },
    ]),
  });

  const deploymentService = createMockDeploymentService();

  const { server } = await startTestBackend({
    features: [
      deploymentPlugin(),
      permissions,
      mockServices.httpAuth.factory({
        defaultCredentials: mockCredentials.user(),
      }),
      testDeploymentServiceFactory(deploymentService),
    ],
  });

  const response = await request(server)
    .post('/api/deployment/deployments/payments-staging/trigger')
    .send({});

  expect(response.status).toBe(202);
  expect(deploymentService.trigger).toHaveBeenCalledTimes(1);
});
```

### 13.3 Verifying the Permission Service Is Called Properly

Beyond status codes, assert the route requests the right permission and resource ref:

```ts
expect(permissions.authorize).toHaveBeenCalledWith(
  [
    expect.objectContaining({
      permission: deploymentTriggerPermission,
      resourceRef: 'payments-staging',
    }),
  ],
  expect.objectContaining({
    credentials: expect.anything(),
  }),
);
```

This catches routes requesting the wrong permission, omitting `resourceRef`, or passing incorrect credentials.

### 13.4 Testing Permission Service Errors

If `permissions.authorize` throws/rejects, the route must never call the deployment service. Verify the error maps to an HTTP error matching the backend's error middleware with zero side effects.

## 14. Testing Collection Endpoints and Query Filtering

For `GET /deployments`, use `authorizeConditional`:

```ts
const ownerCondition = deploymentConditions.isDeploymentOwner({
  ownerRefs: ['group:default/platform-engineers'],
});

const permissions = mockServices.permissions.mock({
  authorizeConditional: jest.fn().mockResolvedValue([
    {
      result: AuthorizeResult.CONDITIONAL,
      pluginId: 'deployment',
      resourceType: DEPLOYMENT_RESOURCE_TYPE,
      conditions: ownerCondition,
    },
  ]),
});
```

Then test the route against a data layer seeded with fixtures:

| Deployment | Owner | Returned to Alex? |
|---|---|---|
| `payments-staging` | `group:default/platform-engineers` | Yes |
| `orders-staging` | `group:default/platform-engineers` | Yes |
| `billing-production` | `group:default/billing` | No |
| `search-staging` | `user:default/sam` | No |

Do not assert only that the response contains two items. Verify:

- No denied resources appear in the response.
- `totalItems` equals the count of permitted resources.
- Subsequent pages continue enforcing the same filter.
- Filters compose properly with tenant/namespace constraints.
- No query branch drops the filter when conditions are empty or malformed.

## 15. Full Integration Testing for the Policy Module

Policy unit tests do not prove the permission backend loaded the right policy module. Route tests using a mocked permission service likewise do not prove the production policy is active.

Maintain an integration test or backend harness loading the real components:

1. Permission backend.
2. Custom permission policy module.
3. Deployment backend plugin.
4. Resource type and rule registrations.
5. Identity resolver/test credentials.
6. Permissions enabled in test configuration.
7. No allow-all policy module loaded alongside the custom policy.

Once the backend starts:

- Send a request as a Platform Engineer identity and verify `ALLOW`.
- Send a request as an outside developer and verify `DENY`.
- Send requests as owner and non-owner for the same deployment.
- Call the collection endpoint and verify conditional filtering.
- Check an unrecognized permission and verify deny-by-default.

### 15.1 Testing Identity Resolvers and Ownership Claims

Group-based policies work only when the sign-in resolver populates accurate ownership refs. Create test identities with:

- Accurate user entity ref.
- Valid group membership.
- User belonging to no groups.
- Missing group membership.
- User switching teams or removed from a group.

Do not mock only `PolicyQueryUser.info` and conclude the production identity resolver works. Integration tests should verify claims generated by the test environment's actual auth flow or user info service.

## 16. Required Test Matrix

Use the matrix below as a baseline for `deployment.create` and `deployment.trigger`.

| Caller | Permission | Resource | Policy/Framework Outcome | Side Effect |
|---|---|---|---|---|
| Platform Engineer | `create` | No resource yet | `ALLOW` | Created |
| Regular Developer | `create` | No resource yet | `DENY` | Not created |
| Anonymous | `create` | No resource yet | `DENY` | Not created |
| Owner | `trigger` | Own staging deployment | `CONDITIONAL` → `ALLOW` | Triggered |
| Non-owner | `trigger` | Another team's staging deployment | `CONDITIONAL` → `DENY` | Not triggered |
| Anonymous | `trigger` | Any deployment | `DENY` | Not triggered |
| Owner | `trigger` | Non-existent resource | `DENY`/Not Found per contract | Not triggered |
| Any caller | Unrecognized permission | Any | `DENY` | Not executed |
| Owner | `trigger` | Permission service error | No valid decision | Not triggered |
| Platform Engineer | `list` | Collection | `CONDITIONAL` + filter | Returns only permitted resources |
| Regular Developer | `list` | Collection | `CONDITIONAL` + filter | Returns only permitted resources |

For resource permissions, distinguish the initial policy decision (`CONDITIONAL`) from the final decision after the framework evaluates rules (`ALLOW` or `DENY`).

## 17. Testing Edge Cases and Common Failures

| Case | What to Verify |
|---|---|
| Unknown permission | Policy returns `DENY` |
| Anonymous caller | Does not build an empty owner condition and allow |
| `UserInfoService` error | Does not fall back to `ALLOW` |
| Missing group claim | Policy denies or returns conditions matching no resources |
| Non-existent resource | Executes no side effects |
| Wrong resource type | Framework does not mis-evaluate rules |
| Wrong `getResources` order | Test detects mismatched resource assignment |
| `apply` differs from `toQuery` | In-memory and database queries return inconsistent results |
| Collection pagination | Counts and pages include only permitted resources |
| Multiple permissions in one request | Returned decisions preserve request order |
| Permission service timeout | Route fails closed |
| Retried request | Does not create duplicate side effects where idempotency is required |
| User changes owner/group | Decisions reflect current claims per policy cache/TTL |

### 17.1 Do Not Swallow Resource Loading Errors

In `getResources`, return `undefined` when a resource does not exist. Convert only not-found errors into `undefined`; database or network errors must surface. If every exception turns into `undefined`, tests may mistake an outage for missing resources.

### 17.2 Do Not Use Mocks to Test Logic Bypassed by Those Mocks

- Mocking `permissions.authorize` to return `ALLOW` tests only that the route lets execution proceed.
- Mocking `permissions.authorize` to return `DENY` tests only that the route blocks side effects.
- Neither test exercises `PermissionPolicy.handle`.
- Policy unit tests do not verify whether routes enforce decisions.
- Rule tests do not verify whether the permission registry registered the rules.
- UI E2E tests do not prove direct API requests are rejected.

Each test layer must assert the exact responsibilities owned by that layer.

## 18. Troubleshooting Failing Tests

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Policy always returns `ALLOW` | Fallback `ALLOW` branch or allow-all policy still loaded | Inspect final branch and loaded modules |
| Policy always returns `DENY` | Mismatched permission object or missing identity claims | Use `isPermission`, inspect user info |
| Unable to build conditional decision | Using basic permission or wrong resource type | Check permission definition and type narrowing |
| Conditional never resolves to `ALLOW` for owner | Mismatched `apply`, owner refs, or resource owner | Check canonical entity refs and fixtures |
| Conditional fails to filter collection | Handler ignores conditions or faulty query adapter | Inspect `authorizeConditional` and filter |
| Route test returns `DENY` yet service still runs | Handler calls service before authorizing or ignores decision | Place permission check before side effects |
| Test passes only with frontend | Backend does not enforce permissions | Call route directly via HTTP tests |
| Integration test ignores custom policy | Policy module unloaded or allow-all module still active | Inspect backend features and config |
| Order-dependent flaky tests | Shared mutable mock state or missing resets | Create fresh fixtures per test, reset mocks |
| Test calls live provider | HTTP integration not mocked | Use MSW and reject unhandled requests |
| Pagination test leaks items | Filter applied only to first page or post-count | Apply filters before pagination/count |

## 19. Running Tests in CI

A permission test pipeline can execute in this order:

1. Policy unit tests.
2. Rule unit tests.
3. Backend route tests with mock permission service.
4. Framework integration tests with real permission backend and policy module.
5. Database tests for `toQuery`, pagination, and counts.
6. E2E smoke tests for permitted and denied users.

Example commands in a Backstage workspace:

```bash
yarn backstage-cli package test
yarn lint
yarn tsc
```

Exact commands depend on the repository's scripts and package manager. Run tests inside the policy/plugin packages, then run integration tests in the appropriate workspace/backend package.

### 19.1 Tests Must Not Call Production Systems

If the plugin performs HTTP integrations:

- Use MSW to intercept real client requests.
- Register mock responses for all allowed requests.
- Fail tests on unmocked requests.
- Never place production tokens in fixtures.
- Never call live deployment providers solely to test permissions.

`@backstage/backend-test-utils` provides `registerMswTestHooks` to wire MSW setup and teardown into the test lifecycle.

## 20. Hands-On Exercise: Testing the Trigger Deployment Policy

### Context

DEVOPS_BACKSTAGE includes a `deployment` plugin. Platform Engineers may create deployments. Service owners may trigger staging deployments for resources they own. Other developers may only view deployments within their team scope. Production deployments require additional policy checks.

### Part A — Preparing Fixtures

1. Create a Platform Engineer user with group ownership claims.
2. Create a Developer user outside Platform.
3. Create a staging deployment owned by the Platform group.
4. Create a deployment owned by another team.
5. Create a non-existent resource fixture.
6. Create an unrecognized permission fixture.

### Part B — Policy Unit Tests

1. Test `deployment.create` returns `ALLOW` for Platform Engineer.
2. Test `deployment.create` returns `DENY` for Developer.
3. Test anonymous callers receive `DENY`.
4. Test `deployment.trigger` returns `CONDITIONAL` for valid users.
5. Test conditional decisions contain the right plugin ID and resource type.
6. Test unknown permissions receive `DENY`.
7. Test `UserInfoService` failures do not fall back to `ALLOW`.

### Part C — Resource Rule Tests

1. Test `apply` returns `true` for owners.
2. Test `apply` returns `false` for non-owners.
3. Test `toQuery` builds the matching filter.
4. Test multiple owner refs.
5. Test empty owner refs.
6. Compare in-memory and database query outputs on the same fixtures.

### Part D — Framework and Route Tests

1. Register the resource type and rules.
2. Test `authorize` for owners and non-owners on the same resource.
3. Test non-existent resources.
4. Test `authorizeConditional` for collections.
5. Test filters exclude unauthorized resources.
6. Use `mockServices.permissions` to confirm `DENY` routes never call `trigger`.
7. Use `mockServices.permissions` to confirm `ALLOW` routes call `trigger` once.
8. Test permission service errors produce zero side effects.

### Part E — Integration Tests

1. Load the permission backend and custom policy module.
2. Enable `permission.enabled`.
3. Verify the allow-all policy is not loaded.
4. Send requests with Platform Engineer identity.
5. Send requests with Developer identity.
6. Send requests as owner and non-owner.
7. Test direct API requests without relying on the frontend.
8. Run all tests in CI.

### Completion Criteria

- Policy unit tests cover `ALLOW`, `DENY`, and `CONDITIONAL`.
- Anonymous callers and unknown permissions are explicitly handled.
- Identity lookup failures do not open access.
- Resource rule `apply` and `toQuery` are equivalent.
- Conditional decisions carry exact plugin ID and resource type.
- `getResources` preserves order and handles not-found accurately.
- `authorize` returns the final decision for specific resources.
- `authorizeConditional` translates into collection filters.
- `DENY` creates zero side effects.
- Route tests hit APIs directly.
- Full integration tests verify the real policy module is active.
- CI runs tests with mocked providers without touching production.

### Self-Check Questions

1. How do `ALLOW`, `DENY`, and `CONDITIONAL` differ?
2. Why does `CONDITIONAL` not equate to full `ALLOW`?
3. Does `PolicyQuery` contain `resourceRef`?
4. When is a policy allowed to return `CONDITIONAL`?
5. Why use `isPermission` before constructing a conditional decision?
6. How should policy unit tests mock `UserInfoService`?
7. Why test anonymous callers and unknown permissions?
8. How must `apply` and `toQuery` remain equivalent?
9. When do you use `authorize` vs. `authorizeConditional`?
10. Why does mocking `permissions.authorize` not prove the real policy is correct?
11. How do you prove `DENY` causes zero side effects?
12. What must be checked to ensure the custom policy module is loaded in the backend?

## 21. References

- [Backstage — Permission Concepts](https://backstage.io/docs/permissions/concepts/)
- [Backstage — Writing a Permission Policy](https://backstage.io/docs/permissions/writing-a-policy/)
- [Backstage — Getting Started with Permissions](https://backstage.io/docs/permissions/getting-started/)
- [Backstage — PermissionPolicy API](https://backstage.io/api/stable/interfaces/_backstage_plugin-permission-node.index.PermissionPolicy.html)
- [Backstage — PolicyQueryUser API](https://backstage.io/api/next/types/_backstage_plugin-permission-node.index.PolicyQueryUser.html)
- [Backstage — Permissions Service](https://backstage.io/docs/backend-system/core-services/permissions/)
- [Backstage — Integrating with the Permission Framework](https://backstage.io/docs/next/golden-path/plugins/integrations/permissions/)
- [Backstage — Testing Backend Plugins and Modules](https://backstage.io/docs/backend-system/building-plugins-and-modules/testing/)
- [Backstage — mockServices API](https://backstage.io/api/stable/interfaces/_backstage_backend-test-utils.index.MockServices.html)
- [Backstage — Authorizing Access to Paginated Data](https://backstage.io/docs/permissions/plugin-authors/04-authorizing-access-to-paginated-data/)

> **Version note:** `PolicyQueryUser`, the Permission Framework, and `@backstage/backend-test-utils` may evolve across releases. Check your installed package versions, particularly for deprecated fields and APIs exported from `/alpha` subpaths. This lesson focuses on policy design and testing; dedicated Content QA review has not yet been performed.
