# Reading Credentials with the auth or httpAuth Service

## Learning Objectives

After this lesson, you will be able to:

- Distinguish the roles of `AuthService`, `HttpAuthService`, and `UserInfoService`.
- Extract authenticated credentials from an HTTP request in a backend plugin.
- Restrict an endpoint to accept only user credentials or accept both user and service credentials.
- Identify the principal using `auth.isPrincipal`.
- Retrieve the user entity reference and ownership claims using `userInfo`.
- Authenticate raw tokens in scenarios requiring token-level handling.
- Generate request tokens to call another backend plugin on behalf of the caller.
- Use service credentials for tasks initiated by the plugin itself.
- Preserve permission context across plugin-to-plugin call chains.
- Properly design endpoints, handle errors, and test authentication.

## 1. Why Does a Backend Plugin Need to Read Credentials?

A backend plugin commonly receives requests from the frontend or from other backend plugins. The plugin needs to know who sent the request in order to decide which data to return, which actions are permitted, and—when calling another service—whether to preserve the original caller's identity or act under the plugin's own identity.

In **DEVOPS_BACKSTAGE**, for example, a Deployment plugin might receive a request to view a Component's rollout. If the request came from a developer, the plugin may need to preserve the developer's identity when querying Catalog so Catalog's permission policy continues to apply. By contrast, a scheduled synchronization job has no initiating user; it must call Catalog using the plugin's own service identity.

Backstage provides three core services to handle these needs:

- `httpAuth`: reads already-authenticated credentials from an HTTP request/response.
- `auth`: authenticates raw tokens, checks principal types, and issues tokens to call other plugins.
- `userInfo`: retrieves additional user principal details such as the user entity reference and ownership entity references.

Each of these three services has a distinct scope. Choosing the right service preserves identity accurately and avoids error-prone manual token handling. [Auth Service](https://backstage.io/docs/next/backend-system/core-services/auth/) · [Http Auth Service](https://backstage.io/docs/backend-system/core-services/http-auth/) · [User Info Service](https://backstage.io/docs/backend-system/core-services/user-info/)

## 2. Distinguishing AuthService and HttpAuthService

| Service | Works with | Primary Responsibility | Example |
| --- | --- | --- | --- |
| `HttpAuthService` (`httpAuth`) | Express request/response | Extract framework-authenticated credentials from requests | Reading user/service identity in a route handler |
| `AuthService` (`auth`) | Raw tokens and credentials objects | Authenticate tokens, inspect principals, issue own service credentials and target plugin request tokens | Calling Catalog on behalf of the caller |
| `UserInfoService` (`userInfo`) | User credentials | Retrieve user entity reference and ownership claims | Checking which owner groups a user belongs to |

### 2.1. HttpAuthService Reads Credentials from Requests

For REST endpoints, this is usually the starting point:

~~~ts
const credentials = await httpAuth.credentials(req);
~~~

`httpAuth.credentials` extracts and returns the authenticated credentials attached to the request. By default, the service accepts user and service credentials, and rejects limited-access credentials.

If an endpoint is strictly for human users, explicitly declare the accepted principals:

~~~ts
const credentials = await httpAuth.credentials(req, {
  allow: ['user'],
});
~~~

The TypeScript return type is then narrowed to user credentials. If a request arrives with service credentials, the call is rejected with an Unauthorized error.

If an endpoint legitimately supports both frontend and backend plugin callers, you can allow both:

~~~ts
const credentials = await httpAuth.credentials(req, {
  allow: ['user', 'service'],
});
~~~

In that case, the plugin must check the principal type before accessing user-specific or service-specific properties.

### 2.2. AuthService Handles Tokens and Credentials

`auth` operates at a lower level than HTTP requests. Common methods:

| Method | Purpose |
| --- | --- |
| `authenticate(token)` | Authenticates a raw Backstage token and returns a credentials object |
| `getOwnServiceCredentials()` | Creates credentials representing the current service/plugin |
| `getPluginRequestToken({ onBehalfOf, targetPluginId })` | Issues a token to call a target backend plugin on behalf of the given credentials |
| `isPrincipal(credentials, type)` | Checks principal type and narrows the TypeScript type |

Inside route handlers, prefer `httpAuth.credentials(req)` rather than manually reading the `Authorization` header and calling `auth.authenticate`. Only call `auth.authenticate` when a plugin genuinely holds a raw token outside a normal HTTP request flow.

### 2.3. UserInfoService Provides User Details

`userInfo` operates only on credentials with a user principal. It can return:

- `userEntityRef`: the Catalog entity reference of the user.
- `ownershipEntityRefs`: the user and the Groups the user belongs to, used in ownership rules.

Example:

~~~ts
const user = await userInfo.getUserInfo(userCredentials);
logger.info('Request from ' + user.userEntityRef);
~~~

Never call `userInfo.getUserInfo` with service credentials. If an endpoint allows both user and service principals, check first using `auth.isPrincipal`.

## 3. Declaring Core Service Dependencies

Backstage backend plugins use dependency injection. A plugin declares services in `deps` and receives their corresponding instances in the `init` callback.

Example plugin that reads credentials and calls Catalog:

~~~ts
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';
import { Router } from 'express';

export const deploymentPlugin = createBackendPlugin({
  pluginId: 'deployment',
  register(env) {
    env.registerInit({
      deps: {
        auth: coreServices.auth,
        httpAuth: coreServices.httpAuth,
        httpRouter: coreServices.httpRouter,
        userInfo: coreServices.userInfo,
        discovery: coreServices.discovery,
        logger: coreServices.logger,
      },
      async init({
        auth,
        httpAuth,
        httpRouter,
        userInfo,
        discovery,
        logger,
      }) {
        const router = Router();

        // Routes are registered on the router.

        httpRouter.use(router);
      },
    });
  },
});
~~~

Declare only the dependencies the plugin actually uses. If it does not call other plugins, omit `discovery`; if it does not need user ownership, omit `userInfo`.

The plugin ID in `createBackendPlugin` must match the plugin ID the backend uses to register routes. In this example, endpoints will have base path `/api/deployment`. [Building Backend Plugins and Modules](https://backstage.io/docs/backend-system/building-plugins-and-modules/)

## 4. Reading User Credentials in an HTTP Route

Suppose the `/me` endpoint serves only signed-in users and must return information about the current user.

~~~ts
router.get('/me', async (req, res, next) => {
  try {
    const credentials = await httpAuth.credentials(req, {
      allow: ['user'],
    });

    const user = await userInfo.getUserInfo(credentials);

    res.json({
      userEntityRef: user.userEntityRef,
      ownershipEntityRefs: user.ownershipEntityRefs,
    });
  } catch (error) {
    next(error);
  }
});
~~~

Request:

~~~http
GET /api/deployment/me
Authorization: Bearer <backstage-user-token>
~~~

Illustrative response:

~~~json
{
  "userEntityRef": "user:default/alice",
  "ownershipEntityRefs": [
    "user:default/alice",
    "group:default/payments-platform"
  ]
}
~~~

In this example:

1. The backend framework verifies request authentication before the route handler executes.
2. `httpAuth.credentials` ensures the request has a user principal matching `allow`.
3. `userInfo.getUserInfo` retrieves the entity reference and ownership claims.
4. The plugin uses those claims for business logic or authorization.

`ownershipEntityRefs` is identity information; it does not automatically grant permission for every action. The plugin must still verify permissions or ownership conditions appropriate to the accessed resource.

## 5. When an Endpoint Accepts Both User and Service Credentials

Some endpoints are called by both the frontend and another backend plugin. For instance, an endpoint returning a deployment summary might receive requests from a developer or from a status aggregation plugin.

In that situation, do not assume every credentials object has a `userEntityRef`. Check the principal type:

~~~ts
router.get('/summary', async (req, res, next) => {
  try {
    const credentials = await httpAuth.credentials(req);

    if (auth.isPrincipal(credentials, 'user')) {
      const user = await userInfo.getUserInfo(credentials);

      res.json({
        callerType: 'user',
        caller: user.userEntityRef,
        ownershipEntityRefs: user.ownershipEntityRefs,
      });
      return;
    }

    if (auth.isPrincipal(credentials, 'service')) {
      res.json({
        callerType: 'service',
      });
      return;
    }

    res.status(403).json({ error: 'Unsupported caller type' });
  } catch (error) {
    next(error);
  }
});
~~~

`auth.isPrincipal` is a type guard: after checking, TypeScript knows the exact principal type and allows accessing the corresponding properties.

A service principal carries an informational `subject` field; do not rely on this value as an authorization rule. Rely on permission policies and request access restrictions to decide which services may perform an operation.

If an endpoint is strictly for users, pass `allow: ['user']` directly when extracting credentials. This states intent clearly and removes unnecessary branches.

## 6. No Need to Call httpAuth Just to Verify a Request

The backend framework already verifies tokens against the authentication policy before the request reaches the plugin. Therefore, you do not need to call `httpAuth.credentials(req)` solely to check whether a token is valid.

Call `httpAuth.credentials` when the route actually needs the credentials, such as to:

- Inspect `principal` to distinguish user vs. service callers.
- Forward credentials to an API client or another service.
- Mint a new token on behalf of the caller.
- Retrieve user details via `userInfo`.

If a route does not need identity or the credentials object, it can simply handle the request after the framework has applied the route's policy.

### 6.1. HttpRouterService Authentication Policies

`httpRouter` manages the policy applied to routes. By default, requests must be authenticated and accept user or service credentials; limited-access credentials are excluded.

For example, a genuinely sensitive-data-free health check endpoint can be opened publicly:

~~~ts
httpRouter.addAuthPolicy({
  path: '/health',
  allow: 'unauthenticated',
});
~~~

The path must match the route registered in the router, including any placeholders. Open only endpoints that require no identity, such as a minimal health check. Never open data endpoints or endpoints with side effects merely to avoid handling authentication.

Adding `httpAuth.credentials(req)` inside a route does not replace `httpRouter` policies; the two serve different purposes. Router policies determine which requests are permitted to enter the plugin, whereas `httpAuth` supplies credentials to route logic.

## 7. Reading Raw Tokens with AuthService

Most backend plugins do not need to handle raw tokens manually. However, an integration may sometimes receive a token from another component in a flow not tied to an Express request. In that case, you can use:

~~~ts
const credentials = await auth.authenticate(rawToken);
~~~

This method validates the token and returns a credentials object. If you need to inspect the principal:

~~~ts
if (auth.isPrincipal(credentials, 'user')) {
  const user = await userInfo.getUserInfo(credentials);
  logger.info('Authenticated user ' + user.userEntityRef);
}
~~~

For limited-access tokens such as cookie credentials, `authenticate` supports an `allowLimitedAccess: true` option. Enable this option only if the plugin is explicitly designed to support cookie-based access. This is rare; most REST endpoints should use standard user or service credentials.

Never manually decode a JWT and trust its payload, implement custom signature verification, or extract tokens from headers manually when `httpAuth` already handles the request flow. Credential verification and issuance should always go through Backstage's core services.

## 8. Calling Another Backend Plugin on Behalf of a User

This is the most important scenario when combining `httpAuth` and `auth`.

Suppose a user calls the Deployment plugin to view Component details. The Deployment plugin must call the Catalog plugin to read the entity. The request to Catalog should preserve the original user's identity so Catalog's permission policy evaluates properly.

Flow:

~~~mermaid
sequenceDiagram
    participant U as Developer
    participant D as Deployment Backend
    participant H as HttpAuthService
    participant A as AuthService
    participant C as Catalog Backend
    U->>D: GET /api/deployment/entity
    D->>H: credentials(req)
    H-->>D: User credentials
    D->>A: getPluginRequestToken(onBehalfOf=user, target=catalog)
    A-->>D: Short-lived request token
    D->>C: GET /api/catalog/... + Bearer token
    C->>C: Verify token and evaluate permissions
    C-->>D: Entity response
    D-->>U: Deployment response
~~~

Issuing the request token:

~~~ts
const callerCredentials = await httpAuth.credentials(req);

const { token } = await auth.getPluginRequestToken({
  onBehalfOf: callerCredentials,
  targetPluginId: 'catalog',
});
~~~

Then calling the target plugin:

~~~ts
const catalogBaseUrl = await discovery.getBaseUrl('catalog');
const catalogPath =
  catalogBaseUrl + '/entities/by-name/component/default/orders-api';

const response = await fetch(catalogPath, {
  headers: {
    Authorization: 'Bearer ' + token,
  },
});

if (!response.ok) {
  throw new Error('Catalog request failed: ' + response.status);
}

const entity = await response.json();
~~~

The endpoint path is merely an example of an entity lookup. In a real plugin, use the endpoint matching the required Catalog operation.

The token is issued for target plugin `catalog` and bound to the caller's credentials. As a result, Catalog receives the caller's context instead of seeing only the Deployment plugin's generic service identity.

### 8.1. Why Preserve Original Credentials?

If you replace user credentials with `auth.getOwnServiceCredentials()` inside a user-initiated request, Catalog sees the request as if the Deployment plugin initiated it on its own. This drops the user's context and can alter permission check outcomes.

Rules:

- Handling an incoming user/service HTTP request: pass `httpAuth.credentials(req)` as `onBehalfOf`.
- Plugin-initiated background task: use `auth.getOwnServiceCredentials()`.
- Downstream client accepts a credentials object directly: pass the credentials if supported instead of minting a token manually.

## 9. Calling Another Plugin Using the Plugin's Own Service Credentials

A scheduled sync job has no incoming user request. For example, the Deployment plugin runs every 10 minutes to refresh an aggregated cache from Catalog.

In that case, the plugin can use its own service credentials:

~~~ts
const ownCredentials = await auth.getOwnServiceCredentials();

const { token } = await auth.getPluginRequestToken({
  onBehalfOf: ownCredentials,
  targetPluginId: 'catalog',
});

const catalogBaseUrl = await discovery.getBaseUrl('catalog');
const response = await fetch(catalogBaseUrl + '/entities', {
  headers: {
    Authorization: 'Bearer ' + token,
  },
});
~~~

Catalog sees the caller as a service plugin rather than a user. Catalog's permission policy and endpoints must allow this service identity to perform the necessary operation.

Never use service credentials for a request executed on behalf of a user when downstream services must enforce that user's permissions.

In the modern backend system, plugin-to-plugin authentication is securely enabled by default: the calling plugin issues a signed token and the target plugin verifies it using the caller's public key. You do not need to create custom shared secrets between plugins for this standard flow. Avoid enabling `backend.auth.dangerouslyDisableDefaultAuthPolicy`; that setting disables default protection and allows unauthenticated requests into plugins. [Service to Service Auth](https://backstage.io/docs/next/auth/service-to-service-auth/)

## 10. Do Not Store or Reuse Request Tokens

`getPluginRequestToken` generates a token intended for a request to a target plugin. Backstage recommends calling this method right before sending the request.

Do not:

- Store tokens in a database or cache.
- Write tokens to logs.
- Reuse an old token for future requests.
- Share a target plugin token with the frontend.
- Use a token issued for one `targetPluginId` to call a different plugin.

Correct example:

~~~ts
import type { BackstageCredentials } from '@backstage/backend-plugin-api';

async function fetchCatalogEntity(
  credentials: BackstageCredentials,
  entityPath: string,
) {
  const { token } = await auth.getPluginRequestToken({
    onBehalfOf: credentials,
    targetPluginId: 'catalog',
  });

  const baseUrl = await discovery.getBaseUrl('catalog');

  return fetch(baseUrl + entityPath, {
    headers: {
      Authorization: 'Bearer ' + token,
    },
  });
}
~~~

Each invocation generates a fresh request token. Tokens have limited lifetimes and specific targets; reusing stale tokens causes expiration failures or wrong permission contexts.

## 11. Backstage Credentials vs. External System Credentials

`auth` and `httpAuth` handle Backstage credentials. They do not automatically yield GitHub OAuth access tokens, cloud provider tokens, or tokens for a CI/CD platform.

Distinction:

| Credential Type | Used For | Appropriate Mechanism |
| --- | --- | --- |
| Backstage user credentials | Identifying a user calling the backend | `httpAuth.credentials` |
| Backstage service credentials | Identifying a backend plugin calling another backend | `auth.getOwnServiceCredentials` |
| Backstage plugin request token | Calling a target backend plugin | `auth.getPluginRequestToken` |
| GitHub/GitLab OAuth token | Calling SCM APIs | Auth provider API or suitable SCM integration |
| Cloud provider credentials | Calling AWS/GCP/Azure APIs | Workload identity, cloud SDK, or integration credential provider |

Do not forward a Backstage user token to GitHub as though it were a GitHub token. When the backend needs to call SCM, use an integration credential provider or the appropriate OAuth token flow. When actions must execute under personal permissions, choose the user-to-service flow appropriate for that provider.

## 12. Common Errors and How to Fix Them

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `httpAuth.credentials` returns Unauthorized | Principal is not in `allow` or token is invalid | Check caller type, token, and route policy |
| User-only endpoint fails when called by a backend plugin | `allow: ['user']` rejects service principals | Use a separate endpoint or allow service if appropriate |
| `userInfo.getUserInfo` fails with service credentials | Service principal is not a user principal | Check with `auth.isPrincipal` before calling |
| Missing ownership entity refs | Sign-in resolver or user identity lacks matching claims | Check UserInfoService and identity data |
| Downstream plugin returns `401` | Expired token, wrong target plugin ID, or missing Bearer token | Mint a fresh token right before the request and verify target |
| Downstream plugin returns `403` | Permission policy denies the principal or action | Check caller credentials, permissions, and ownership |
| User turns into a service in downstream call | Used `getOwnServiceCredentials` during a user-initiated request | Pass credentials extracted from the request as `onBehalfOf` |
| Background task is rejected | Service credentials not used or policy denies service principal | Use `getOwnServiceCredentials` and configure policy appropriately |
| Valid token but route never reaches handler | `httpRouter` auth policy blocks the request | Check route policy and auth configuration |
| Cookie-based request is rejected | Route does not permit `user-cookie` or lacks `allowLimitedAccess` | Configure only when limited access is genuinely needed |
| Manual token parsing fails to extract identity | Unnecessary raw token handling | Use `httpAuth.credentials(req)` |
| Calling GitHub API returns `401` | Mistakenly passing a Backstage token instead of a GitHub token | Use GitHub Auth API or integration credentials |

## 13. Testing Credentials and Plugin Call Flows

A backend plugin should test both accepted principals and rejected principals.

| Case | Expected Result |
| --- | --- |
| User token calls a user-only endpoint | Credentials returned with user principal |
| Service token calls a user-only endpoint | Rejected |
| User token calls a user/service endpoint | Recognized as user |
| Service token calls a user/service endpoint | Recognized as service |
| User credentials forwarded to Catalog | Catalog receives request in user context |
| Service credentials used in a background job | Catalog receives request in service context |
| Stale request token reused after expiration | Downstream request fails; fresh token succeeds |
| Service credentials passed to UserInfoService | Rejected or prevented by type guard |

### 13.1. Unit Testing a User-Only Route

When testing a router, you can inject a mock `httpAuth` to control returned credentials:

~~~ts
const httpAuth = {
  credentials: jest.fn().mockResolvedValue(userCredentials),
};

const userInfo = {
  getUserInfo: jest.fn().mockResolvedValue({
    userEntityRef: 'user:default/alice',
    ownershipEntityRefs: ['user:default/alice'],
  }),
};
~~~

Verify that the route returns the expected identity and `userInfo` is called only with user credentials. For service principal branches, mock `auth.isPrincipal` or supply a credentials object with the corresponding principal to test the handling path.

### 13.2. Integration Testing Plugin-to-Plugin Auth

Integration tests should verify:

1. The source plugin extracts credentials from the request.
2. `getPluginRequestToken` is called with the expected credentials and target plugin ID.
3. The Authorization header is sent to the target plugin.
4. The target plugin verifies the token and identifies the right principal.
5. The target plugin's permission policy allows or denies based on the principal.

Do not print real tokens in assertion output or test logs. You can verify the header is present and the token is passed in the right place without logging the full value.

## 14. Process for Selecting the Right Service

1. **Identify the request source:** does the route serve the frontend, another plugin, or a background task?
2. **Choose httpAuth:** when extracting credentials from an Express request.
3. **Restrict principals:** pass allow user when only users may call the endpoint.
4. **Choose auth:** when authenticating raw tokens, checking principal types, or minting request tokens.
5. **Choose userInfo:** when needing user entity refs or ownership claims.
6. **Preserve caller context:** for upstream calls inside a request handler, pass extracted credentials as onBehalfOf.
7. **Use service identity:** for plugin-initiated batch/scheduled tasks, use getOwnServiceCredentials.
8. **Mint tokens just in time:** call getPluginRequestToken right before the request and specify the exact targetPluginId.
9. **Check downstream permissions:** ensure the target plugin applies policies for the proper user/service principal.
10. **Test all branches:** user, service, unauthorized, forbidden, and expired tokens.

## 15. Hands-on Exercises

### Exercise A — Reading User Identity

The Deployment plugin has a `/me` endpoint that must return the user entity reference and ownership claims.

Requirements:

1. Declare dependencies on httpAuth and userInfo.
2. Use httpAuth.credentials(req, { allow: ['user'] }).
3. Call userInfo.getUserInfo.
4. Write the JSON response and handle errors.
5. Explain why service credentials are rejected.

### Exercise B — An Endpoint Accepting Both User and Service

The `/summary` endpoint is called by both the frontend and another backend plugin.

Requirements:

1. Extract credentials without restricting solely to users.
2. Use auth.isPrincipal to distinguish user vs. service.
3. Call userInfo only for user principals.
4. Define appropriate response payloads for each caller type.

### Exercise C — Calling Catalog on Behalf of a User

A developer calls the Deployment plugin; the plugin needs to read a Component from Catalog.

Requirements:

1. Extract caller credentials from the request.
2. Issue a request token with targetPluginId set to catalog.
3. Call Catalog via the Discovery Service.
4. Send the token in the Authorization header.
5. Explain why getOwnServiceCredentials must not be used in this flow.

### Exercise D — Background Task Calling Catalog

A scheduled job in the Deployment plugin needs to list entities every 10 minutes.

Requirements:

1. Obtain service credentials using auth.getOwnServiceCredentials.
2. Issue a request token for Catalog.
3. Call the required Catalog endpoint.
4. Determine which permissions the service principal needs.
5. Explain why tokens are not persisted between runs.

### Exercise E — Distinguishing Backstage Tokens and GitHub Tokens

A plugin needs to read Component metadata from Catalog and read a repository from GitHub.

Requirements:

1. Choose httpAuth/auth for internal Backstage requests.
2. Choose GitHub Auth API or integration credentials for SCM.
3. Explain why a Backstage token cannot be used to call the GitHub API.
4. Design tests for both credential flows.

## 16. Key Takeaways

`httpAuth` is the primary choice when a backend route needs credentials from an HTTP request. `auth` handles raw tokens and creates request tokens to call other backend plugins. `userInfo` provides additional details for user principals.

For requests acting on behalf of a user, always preserve the original credentials when issuing request tokens for target plugins. For plugin-initiated tasks, use the plugin's own service credentials. Restrict principals according to endpoint needs, never parse or store tokens manually, and distinguish Backstage credentials from external system tokens.

## Official Reference Documentation

- [Auth Service](https://backstage.io/docs/next/backend-system/core-services/auth/)
- [Http Auth Service](https://backstage.io/docs/backend-system/core-services/http-auth/)
- [User Info Service](https://backstage.io/docs/backend-system/core-services/user-info/)
- [Http Router Service](https://backstage.io/docs/backend-system/core-services/http-router/)
- [Service to Service Auth](https://backstage.io/docs/next/auth/service-to-service-auth/)
- [Building Backend Plugins and Modules](https://backstage.io/docs/backend-system/building-plugins-and-modules/)
- [Authentication in Backstage](https://backstage.io/docs/auth/)
