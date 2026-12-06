# Using auth, httpAuth, and userInfo Services by Responsibility in Backstage

## 1. Lesson Objectives

In the **DEVOPS_BACKSTAGE** module, Backstage is used to build a developer portal combining the **Software Catalog**, ownership metadata, **Software Templates**, and **TechDocs** into a self-service experience. When a developer calls a backend API, a plugin needs to know where the request came from, what type of credential it carries, and whether it must call another plugin on the user's behalf.

Backstage's Backend System provides three core services directly addressing this:

- **`coreServices.auth`:** operates at the token and credentials-object level; authenticates tokens, checks principals, and mints tokens to call other plugins.
- **`coreServices.httpAuth`:** extracts verified credentials from HTTP requests/responses.
- **`coreServices.userInfo`:** retrieves Catalog User details and entity ownership refs from user credentials.

The three services are related yet have distinct responsibilities. Using the right service keeps plugins from parsing tokens manually, propagating the wrong identity across plugins, or confusing user info with granted permissions.

After completing this lesson, learners will be able to:

1. Distinguish the responsibilities of `auth`, `httpAuth`, and `userInfo`.
2. Declare dependencies via `coreServices` in a backend plugin.
3. Extract user/service credentials from HTTP requests.
4. Retrieve User entity references and ownership entity references.
5. Mint tokens to call other backend plugins under a user or service principal.
6. Design secure endpoints, control principals, and avoid authentication/authorization mistakes.

## 2. Distinguishing the Three Core Services

| Service | Typical Input | Primary Responsibility | Typical Output |
| --- | --- | --- | --- |
| `auth` | Raw token or credentials object | Verify tokens, check principal types, create credentials/tokens for plugin calls | Credentials object, token to call another plugin |
| `httpAuth` | Express HTTP request | Extract framework-verified credentials from the request | User credentials or service credentials |
| `userInfo` | User credentials | Fetch the user's Catalog identity and ownership info | `userEntityRef`, `ownershipEntityRefs` |

A simple way to remember:

- **`httpAuth` answers:** what credentials does this request carry?
- **`auth` answers:** which principal do these credentials represent, and which plugin can they call?
- **`userInfo` answers:** if the principal is a user, what are their User entity and ownership refs?

These services do not replace one another. `userInfo` does not extract HTTP tokens; `httpAuth` does not return ownership lists; `auth` does not decide whether a user may view or modify a business entity.

## 3. Placing the Three Services in the Request Flow

~~~mermaid
flowchart TD
  Client["Frontend / service caller"]
  Request["HTTP request<br/>Authorization credential"]
  Router["Backstage httpRouter<br/>authentication barrier"]
  Handler["Plugin route handler"]
  HttpAuth["httpAuth.credentials(req)"]
  Auth["auth service<br/>principal / token operations"]
  UserInfo["userInfo.getUserInfo(credentials)"]
  Permission["Permission policy / business authorization"]
  Action["Business logic / call another plugin"]
  Client --> Request --> Router --> Handler
  Handler --> HttpAuth
  HttpAuth --> Auth
  HttpAuth --> UserInfo
  UserInfo --> Permission
  Auth --> Action
  Permission --> Action
~~~

The Backstage backend framework authenticates requests against `httpRouter` policy before the route handler runs. Handlers call `httpAuth.credentials` when they need credentials for downstream processing—for instance, identifying the user, distinguishing user vs. service, or forwarding identity to another plugin.

If a route does not need to interact with credentials, there is no need to call `httpAuth.credentials` solely to confirm a token is valid. The framework already handles incoming authentication per the router's auth policy.

## 4. Dependency Injection in Backend Plugins

Core services are exposed through the `coreServices` namespace from `@backstage/backend-plugin-api`. Plugins declare required services in the `deps` field of `registerInit`:

~~~ts
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';
import { Router } from 'express';

export const identityExamplePlugin = createBackendPlugin({
  pluginId: 'identity-example',
  register(env) {
    env.registerInit({
      deps: {
        auth: coreServices.auth,
        httpAuth: coreServices.httpAuth,
        userInfo: coreServices.userInfo,
        httpRouter: coreServices.httpRouter,
      },
      async init({ auth, httpAuth, userInfo, httpRouter }) {
        const router = Router();

        // Routes are declared in the sections below.
        httpRouter.use(router);
      },
    });
  },
});
~~~

Meaning:

- `coreServices.auth` injects the token/credentials service.
- `coreServices.httpAuth` injects the service that reads credentials from HTTP requests.
- `coreServices.userInfo` injects the service that fetches User details.
- `coreServices.httpRouter` mounts the plugin's router under its base path, typically `/api/identity-example`.

Declare only the dependencies your plugin actually uses. Never instantiate singleton token services yourself or parse headers manually when core services handle that responsibility.

## 5. `httpAuth` — Extracting Credentials from HTTP Requests

### 5.1. Retrieving Request Credentials

Inside a route handler, call `httpAuth.credentials(req)` to obtain the verified credentials object:

~~~ts
router.get('/whoami', async (req, res) => {
  const credentials = await httpAuth.credentials(req);

  res.json({
    principal: credentials.principal,
  });
});
~~~

By default, `httpAuth.credentials` accepts both user credentials and service credentials, but not limited-access credentials. The result is a credentials object containing the caller's principal.

Never assume every request comes from a human user. Backend plugins can call one another using service credentials; endpoints must clearly define which principal types are allowed.

### 5.2. Allowing Only User Principals

If an endpoint requires a human user identity, pass `allow: ['user']`:

~~~ts
router.get('/profile', async (req, res) => {
  const credentials = await httpAuth.credentials(req, {
    allow: ['user'],
  });

  res.json({
    userEntityRef: credentials.principal.userEntityRef,
  });
});
~~~

Benefits:

- Requests carrying service credentials are rejected.
- TypeScript knows the principal is a user and narrows the type accordingly.
- The handler can read `userEntityRef` without guessing the principal type.

Use `allow: ['user']` only when the endpoint truly requires a user identity. If an endpoint serves both user and service callers, keep both allowed and branch using `auth.isPrincipal`.

### 5.3. Limited-Access Credentials

`httpAuth.credentials` accepts `allowLimitedAccess: true` for certain cookie-based access flows. This is a rare case—for instance, when a browser needs to load static assets in a Backstage-supported flow.

Do not enable this option by default. If a route needs cookie-based access, you must declare the matching auth policy on `httpRouter` and understand the credential's restrictions. Ordinary plugins should use standard user/service credentials.

## 6. `userInfo` — Retrieving User Entities and Ownership

### 6.1. Getting Info for the Current User

`userInfo.getUserInfo(credentials)` accepts user credentials and returns information extracted during sign-in. Two key fields:

- `userEntityRef`: the User's entity reference in the Catalog, e.g., `user:default/alice.nguyen`.
- `ownershipEntityRefs`: list of entity references for the user and Groups through which the user holds ownership.

Example:

~~~ts
router.get('/me', async (req, res) => {
  const credentials = await httpAuth.credentials(req, {
    allow: ['user'],
  });

  const info = await userInfo.getUserInfo(credentials);

  res.json({
    userEntityRef: info.userEntityRef,
    ownershipEntityRefs: info.ownershipEntityRefs,
  });
});
~~~

Illustrative response:

~~~json
{
  "userEntityRef": "user:default/alice.nguyen",
  "ownershipEntityRefs": [
    "user:default/alice.nguyen",
    "group:default/platform-engineering"
  ]
}
~~~

Actual lists depend on your application's identity data and resolver/ownership configuration. Never hardcode sample outputs into plugins.

### 6.2. `userInfo` Accepts User Credentials Only

`userInfo` does not handle service principals. If a route accepts both user and service callers, check the principal first:

~~~ts
router.get('/caller', async (req, res) => {
  const credentials = await httpAuth.credentials(req);

  if (auth.isPrincipal(credentials, 'user')) {
    const info = await userInfo.getUserInfo(credentials);

    res.json({
      principalType: 'user',
      userEntityRef: info.userEntityRef,
      ownershipEntityRefs: info.ownershipEntityRefs,
    });
    return;
  }

  res.json({
    principalType: 'service',
  });
});
~~~

Never call `userInfo.getUserInfo` with service credentials; service principals have no User entity or ownership under this service's contract.

### 6.3. Ownership Does Not Automatically Grant Permissions

`ownershipEntityRefs` indicates which entities the user or associated Groups are considered to own. This provides useful context for permission policies or business logic.

However:

- Ownership does not automatically allow every edit or delete operation.
- A user can belong to a Group while the permission framework still denies an action.
- Some entities enforce dedicated access policies beyond ownership alone.
- The backend must enforce authorization through permission policies or appropriate business rules.

Do not write checks like "allow all actions if the user has an ownership ref" unless organizational policy explicitly specifies that behavior.

## 7. `auth` — Authenticating Tokens and Managing Credentials

`auth` works at the token and credentials-object level. Common operations:

| Method | Purpose |
| --- | --- |
| `auth.authenticate(token)` | Verify a raw token and convert it to a credentials object |
| `auth.isPrincipal(credentials, 'user')` | Check whether credentials represent a user principal and narrow the type |
| `auth.isPrincipal(credentials, 'service')` | Check for a service principal |
| `auth.getOwnServiceCredentials()` | Obtain credentials representing the current plugin/service |
| `auth.getPluginRequestToken(...)` | Mint a token to call another backend plugin |

In standard request handlers, prefer `httpAuth.credentials` over extracting a token and calling `auth.authenticate`. `authenticate` is meant for special cases where a plugin genuinely holds a raw token outside a standard HTTP flow.

### 7.1. Checking Principals

Example:

~~~ts
const credentials = await httpAuth.credentials(req);

if (auth.isPrincipal(credentials, 'user')) {
  // credentials.principal.userEntityRef is typed as a user principal.
} else if (auth.isPrincipal(credentials, 'service')) {
  // This is a call from a backend service.
}
~~~

Principal checks let code clearly distinguish user-originated requests from calls made by other plugins. Never infer principals from header names, URLs, query parameters, or client-submitted payloads.

### 7.2. Obtaining Credentials for the Plugin Itself

For plugin-initiated background tasks without an originating user request, use:

~~~ts
const ownCredentials = await auth.getOwnServiceCredentials();
~~~

These credentials represent the current service. Pass them as `onBehalfOf` to `getPluginRequestToken` when calling other plugins. Never spoof a specific user for background tasks.

## 8. Calling Another Backend Plugin Under the Caller's Identity

A key use case is a plugin receiving a user request and then calling the Catalog backend to fetch entities. Minting a token with the plugin's own identity would drop the caller's context and permissions.

Forward the request's credentials via `getPluginRequestToken`:

~~~ts
router.get('/owned-components', async (req, res) => {
  const callerCredentials = await httpAuth.credentials(req, {
    allow: ['user'],
  });

  const { token } = await auth.getPluginRequestToken({
    onBehalfOf: callerCredentials,
    targetPluginId: 'catalog',
  });

  // catalogEndpoint is the Catalog URL previously resolved via discovery.
  const catalogResponse = await fetch(catalogEndpoint, {
    headers: {
      Authorization: 'Bearer ' + token,
    },
  });

  if (!catalogResponse.ok) {
    throw new Error('Catalog request failed: ' + catalogResponse.status);
  }

  res.json(await catalogResponse.json());
});
~~~

This example assumes the plugin injected the Discovery service and resolved `catalogEndpoint` beforehand. In real applications, you can use an existing HTTP/Catalog client instead of `fetch`; what matters is sending the token in the backend request and never returning internal tokens to the frontend.

Processing flow:

1. `httpAuth.credentials` retrieves the caller's verified credentials.
2. `auth.getPluginRequestToken` mints a token targeted at `catalog`.
3. The token carries the original principal context via service-to-service auth.
4. The plugin sends the token in the `Authorization` header to Catalog.
5. The Catalog backend verifies the token and applies permissions appropriate for that principal.

**Never mint a token with own service credentials when executing an action on behalf of a user.** Doing so turns the caller into a service principal and can alter permission evaluation results.

### Do Not Store and Reuse Tokens

Tokens minted by `getPluginRequestToken` expire. Generate a fresh token immediately before each outgoing request; never persist them long-term in a database, cache, or variable shared across subsequent requests. Expired tokens cause authentication failures and stale permission contexts.

## 9. Calling Another Plugin in a Background Task

Not every backend call starts from an HTTP request. For instance, a scheduler runs a job to sync metadata or index data. Here, the plugin initiates the work itself and uses its own service principal:

~~~ts
const ownCredentials = await auth.getOwnServiceCredentials();

const { token } = await auth.getPluginRequestToken({
  onBehalfOf: ownCredentials,
  targetPluginId: 'catalog',
});

// Use the token immediately in the backend request to Catalog.
~~~

Differences:

| Context | `onBehalfOf` Value |
| --- | --- |
| Request handler serving a user | Credentials from `httpAuth.credentials(req)` |
| Request handler called by a backend service | Service credentials from the request |
| Background job initiated by the plugin | `auth.getOwnServiceCredentials()` |

Choosing the right caller identity ensures permissions and audit logs accurately reflect who/which component initiated the action.

## 10. `httpRouter` and Endpoint Auth Policies

`httpRouter` registers routes and manages the auth policy enforced on them. In the backend system, the default policy requires authenticated requests and accepts user/service credentials, excluding limited-access credentials.

Default route example:

~~~ts
httpRouter.use(router);
~~~

There is no need to add custom middleware to parse Bearer tokens when routes use the backend's standard authentication. The framework verifies tokens before requests reach the handler.

### Public or Cookie-Based Routes

Special routes may require different policies—for example, static assets:

~~~ts
httpRouter.addAuthPolicy({
  path: '/static/:id',
  allow: 'unauthenticated',
});
~~~

This opens the route to unauthenticated requests; use it only when the content is genuinely public and risk-assessed. If a route needs user-cookie/limited access, declare the documented policy and enable `allowLimitedAccess` only for explicitly designed cases.

Never open public routes for APIs containing private Catalog data, user data, or state-changing operations. Keep the default policy for endpoints requiring authentication.

## 11. Authentication, Identity, and Authorization Are Three Distinct Concerns

| Layer | Goal | Related Components |
| --- | --- | --- |
| Authentication | Verify request/token comes from a valid principal | Backend auth framework, `auth`, `httpRouter` |
| Identity context | Identify which user/service the principal is and their ownership refs | `httpAuth`, `userInfo` |
| Authorization | Decide whether the principal may perform an action | Permission framework and business policy |

Example:

- `httpAuth` confirms the request carries valid user credentials.
- `userInfo` identifies the caller as `user:default/alice.nguyen` along with relevant Group ownership refs.
- Permission policies decide whether Alice can create a repository, view an entity, or run a template.

Never skip authorization simply because authentication succeeded. Likewise, never trust a User entity reference submitted by the frontend as identity proof; the backend must derive identity from verified credentials.

## 12. Common Errors and Resolutions

| Error | Cause | Resolution |
| --- | --- | --- |
| `httpAuth.credentials` throws Unauthorized | Request lacks a token, token is invalid/expired, or principal is disallowed | Check caller credentials and auth policy |
| Service calls a user-only endpoint | Route uses `allow: ['user']` while caller is a service | Check if endpoint should truly be user-only; if services are supported, handle both principals |
| `userInfo.getUserInfo` fails with service credentials | Service does not accept service principals | Check with `auth.isPrincipal` before calling |
| User entity not found | Sign-in resolver mis-mapped or User missing from Catalog | Check resolver and User entity reference |
| Unexpected ownership refs | Catalog membership/ownership or sign-in context out of sync | Check Group/User mapping and ownership data |
| Catalog call returns 401/403 | Token has wrong target plugin, expired, or wrong principal forwarded | Mint a fresh token with exact `targetPluginId` and `onBehalfOf` |
| Different permission results for user vs. service | Two principals hold different permissions | Inspect permission policy and caller type |
| Token expires in long-running job | Token minted early and reused | Generate token right before each request |
| API accessed unauthenticated | Route accidentally opened with `unauthenticated` policy | Audit `httpRouter.addAuthPolicy` and backend config |

### Diagnostic Workflow

1. Determine whether the request comes from a frontend user or a backend service.
2. Check whether the route uses the default auth policy or an exception policy.
3. Verify credentials extracted by `httpAuth`.
4. Inspect the principal using `auth.isPrincipal`.
5. If a user, call `userInfo` to verify User reference and ownership refs.
6. If calling another plugin, check `targetPluginId` and token minting.
7. Check permission policies on the target plugin.
8. Read logs safely; never write raw tokens or secrets to logs.

## 13. Security Practices When Using the Three Services

- **Do not parse tokens manually:** use `httpAuth.credentials` in request handlers.
- **Do not trust client-supplied identity:** obtain User entity references from verified credentials and `userInfo`.
- **Do not treat ownership as absolute permission:** use the permission framework or business authorization.
- **Do not substitute service identity when user identity is needed:** preserve caller credentials via `onBehalfOf`.
- **Do not persist internal tokens:** mint tokens immediately before each plugin call.
- **Do not open public routes indiscriminately:** keep the default auth policy and justify any exceptions.
- **Do not call `userInfo` for service principals:** check the principal type first.
- **Do not log credentials:** log only entity references, plugin IDs, request IDs, or non-sensitive diagnostics.
- **Do not disable default backend auth in production:** `backend.auth.dangerouslyDisableDefaultAuthPolicy` lets unauthenticated requests reach plugins and strips vital backend protection.

## 14. Practice Exercise

**Scenario:** The `service-insights` plugin exposes `GET /api/service-insights/owned-components`. The endpoint must retrieve Components owned by the current User or Groups the User belongs to by calling the Catalog backend.

**Requirements:**

1. Declare dependencies `auth`, `httpAuth`, `userInfo`, and `httpRouter`.
2. Use `httpAuth.credentials(req, { allow: ['user'] })` to accept only user principals.
3. Use `userInfo.getUserInfo` to retrieve `userEntityRef` and `ownershipEntityRefs`.
4. Mint a plugin request token for `catalog` with `onBehalfOf` set to the user's credentials.
5. Call the Catalog API using the minted token and filter appropriately using ownership refs.
6. Never return the token to the frontend and never store it for reuse.
7. Verify that service-principal requests are rejected on this user-only endpoint.
8. Explain why ownership refs do not replace permission policies.

**Completion criteria:** the endpoint accepts only user credentials; returns data scoped to User/Group ownership context; preserves caller identity when calling Catalog; exposes no tokens; and still respects Catalog permissions.

## 15. Backend Plugin Review Checklist

- [ ] Plugin injects core services via `coreServices`.
- [ ] `httpRouter` retains the default auth policy for protected endpoints.
- [ ] `httpAuth.credentials` is called only when the handler needs to inspect/use credentials.
- [ ] User-only endpoints specify `allow: ['user']`.
- [ ] Endpoints supporting both users and services branch via `auth.isPrincipal`.
- [ ] `userInfo` receives only user credentials.
- [ ] `userEntityRef` and `ownershipEntityRefs` are read from services, never from client input.
- [ ] Authorization is checked separately via permission/business policies.
- [ ] Calls to other plugins pass the right `onBehalfOf` and `targetPluginId`.
- [ ] Tokens are minted right before each request and never cached/reused.
- [ ] Background tasks use own service credentials.
- [ ] No token logging, unintended public routes, or disabled auth policies.

## 16. Key Takeaways

`httpAuth` handles credentials from HTTP requests; `auth` verifies and operates on tokens/credentials, including minting tokens for calling other backend plugins; `userInfo` supplies the User entity reference and ownership refs when the caller is a user. Extract credentials from requests, preserve the right principal across plugin calls, check principal types before using `userInfo`, and always perform authorization separately. This provides the foundation for **DEVOPS_BACKSTAGE** plugins to access Catalog, Software Templates, and internal APIs with accurate identities and permissions.

## References

- [Backstage — Auth Service](https://backstage.io/docs/backend-system/core-services/auth/)
- [Backstage — Http Auth Service](https://backstage.io/docs/backend-system/core-services/http-auth/)
- [Backstage — User Info Service](https://backstage.io/docs/backend-system/core-services/user-info/)
- [Backstage — Http Router Service](https://backstage.io/docs/backend-system/core-services/http-router/)
- [Backstage — Service to Service Auth](https://backstage.io/docs/auth/service-to-service-auth/)
- [Backstage — Core Backend Services](https://backstage.io/docs/backend-system/core-services/)
- [Backstage — Backend Plugin Authentication Example](https://backstage.io/docs/plugins/backend-plugin/)
