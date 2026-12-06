# Reviewing the Default Auth Policy and Unauthenticated Endpoints

## Lesson Objectives

After completing this lesson, you will be able to:

- Explain the default auth policy of the new Backstage backend and the accepted credential types.
- Distinguish default-protected routes, anonymous-allowed routes, user-cookie routes, and sign-in protocol endpoints.
- Identify backend-level health check endpoints and exceptions declared by individual plugins.
- Use `HttpRouterService` to exempt only the specific route that requires unauthenticated access.
- Audit proxy settings, external service tokens, and the option that disables the default auth policy.
- Test endpoints with HTTP requests and audit public access points in the **DEVOPS_BACKSTAGE** portal.

## 1. What Is the Default Auth Policy?

The new Backstage backend is designed on a **secure-by-default** principle for routes. When a plugin registers HTTP routes through `coreServices.httpRouter`, the framework requires requests to carry valid Backstage credentials before forwarding them to the plugin's handler.

This policy is called the **default auth policy**. By default, requests must be authenticated with one of two credential types:

- **User credentials:** requests executed under the identity of a Backstage user.
- **Service credentials:** requests executed by a backend plugin or a service system granted valid credentials.

The default auth policy does not accept limited-access user tokens by default. Those restricted tokens are used in certain cookie-based access flows; plugins must explicitly declare a `user-cookie` policy and allow limited access when reading credentials.

```mermaid
flowchart TD
    A[HTTP request to plugin route] --> B{Has Backstage credential?}
    B -->|Valid user token| C[Default auth policy allows]
    B -->|Valid service token| C
    B -->|No token| D[401 Unauthorized]
    B -->|Invalid or expired token| D
    B -->|Limited-access token| E[Not accepted by default]
    C --> F[Plugin route handler]
    E --> D
```

For example, if the `catalog` plugin exposes `GET /entities`, the full path is typically:

```text
/api/catalog/entities
```

In the new backend, requests lacking valid credentials are blocked at the HTTP auth layer before the plugin's entity-handling logic runs. This applies even if the Express handler writes no authentication middleware of its own.

### 1.1. Version Scope

Backstage began rolling out this secure-by-default backend model alongside the new auth service in the 1.24 release line. Plugins using the new backend system are protected by the default auth policy. Current plugin documentation describes the secure-by-default model from 1.25 onward.

A key condition is that the application uses the **new backend system**. An older application still on the legacy backend system may rely on custom middleware or legacy API guards; never assume legacy routes share the same policy.

In the new backend, initialization typically looks like:

```ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();
backend.add(import('@backstage/plugin-auth-backend'));
backend.add(import('@backstage/plugin-catalog-backend'));
backend.start();
```

If a repository still uses legacy backend initialization, inspect existing authentication middleware and follow the migration plan in the documentation for your version.

## 2. Where Does the Default Auth Policy Apply?

`HttpRouterService` attaches authentication policies to routes registered by backend plugins. A typical plugin route is mounted under:

```text
/api/<plugin-id>/<route>
```

Examples:

| Plugin ID | Route Declared in Plugin | Full URL |
| --- | --- | --- |
| catalog | /entities | /api/catalog/entities |
| scaffolder | /tasks | /api/scaffolder/tasks |
| inventory | /health | /api/inventory/health |
| inventory | /items/:id | /api/inventory/items/<id> |

The default policy protects plugin routes regardless of whether the handler calls `httpAuth.credentials()`. Handlers still use Auth/HttpAuth services to read identity and distinguish users from services when business logic requires it, while the default barrier blocks unauthenticated requests beforehand.

### 2.1. Default Auth Policy Is Not a Permission Policy

| Mechanism | Question | Example |
| --- | --- | --- |
| **Authentication / default auth policy** | Does the request carry a valid Backstage identity or credential? | Has a valid user token or service token. |
| **Authorization / Permission Framework** | What actions is that identity allowed to perform? | Whether the user may execute a Software Template or read a specific resource. |

A request with a valid user token can pass the default auth policy yet still be denied by a permission policy. Conversely, if a route allows anonymous access, requests can still be denied by a permission policy because the principal is unauthenticated.

When the Permission Framework is enabled, unauthenticated requests are represented accurately as an unauthenticated identity; the policy decides which permissions, if any, are allowed for that identity. Marking a route public does not automatically grant all permissions.

### 2.2. Backend APIs and Frontend Bundles Are Different Scopes

The default auth policy protects backend plugin HTTP routes. It does not automatically make frontend JavaScript/CSS files private. Operators must separately evaluate how the frontend app is served, CDN/reverse proxy controls, and public entry point mechanisms if static UI assets also need protection.

Do not assume enabling the default auth policy means every byte of the portal can only be downloaded after sign-in. Review your threat model and corresponding frontend/backend configurations.

## 3. Endpoint Categories to Identify

When auditing endpoints, distinguish these categories:

| Endpoint Category | Example | Needs Backstage Bearer Token Before Request? | Control Mechanism |
| --- | --- | --- | --- |
| Standard plugin API | /api/catalog/entities | Yes | Default auth policy |
| Root health check | /.backstage/health/v1/readiness | Typically no | Root Health / Root HTTP Router and ingress |
| Auth provider flow | /api/auth/github/start, /handler/frame | No pre-existing Backstage token needed to start flow | Auth backend, OAuth/OIDC state, callback/origin validation, and provider |
| Exempted plugin route | /api/inventory/health | No | `httpRouter.addAuthPolicy` with `unauthenticated` |
| Cookie-based plugin route | /api/techdocs/static/:id | Full bearer token not needed; valid cookie required | `user-cookie` and limited-access handling |
| Public proxy endpoint | /api/proxy/public-status | No, if configured `dangerously-allow-unauthenticated` | Proxy config and upstream controls |
| API for automated systems | /api/events/... | Requires service credential or static external token | `backend.auth.externalAccess` and access restrictions |

There is no single fixed list for every Backstage installation. The set of unauthenticated endpoints depends on the version, installed plugins, how each plugin declares auth policies, and proxy configuration.

## 4. Root Health Check Endpoints

Backstage provides the **Root Health Service** for backend-level health checks. With default configuration, `rootHttpRouter` exposes two endpoints:

```text
/.backstage/health/v1/liveness
/.backstage/health/v1/readiness
```

Meaning:

- **Liveness:** indicates whether the backend process is alive and able to continue running.
- **Readiness:** indicates whether the backend is ready to receive traffic based on registered service health checks.

These endpoints live at the backend root, not under `/api/<plugin-id>`. They are served by the Root Health Service and are typically used by Kubernetes probes, load balancers, or monitoring systems.

Local check examples:

```bash
curl -i http://localhost:7007/.backstage/health/v1/liveness
curl -i http://localhost:7007/.backstage/health/v1/readiness
```

Successful responses usually return HTTP 200 with a JSON status payload. While the backend is starting, shutting down, or if a service is unready, readiness can return an error status so the deployment platform stops routing traffic to that instance.

Custom headers can be added to health responses:

```yaml
backend:
  health:
    headers:
      service-name: devops-backstage
```

Headers help monitoring tools distinguish services in multi-backend environments. Health endpoints should never return tokens, database connection info, stack traces, or sensitive configuration details.

**Deployment note:** root health endpoints are infrastructure health routes. Reverse proxies, ingress controllers, or network policies outside Backstage may still restrict caller sources. Verify the actual network path from health probes to the backend.

## 5. Authentication Provider Endpoints

Authentication Providers must accept sign-in initiation requests before a user has a Backstage user token. The auth backend exposes routes keyed by provider ID. For the `github` provider, common endpoints include:

```text
/api/auth/github/start
/api/auth/github/handler/frame
/api/auth/github/refresh
/api/auth/github/logout
```

Providers may support additional methods or endpoints depending on their implementation. Route roles:

| Endpoint | Role |
| --- | --- |
| /start | Initiates login flow, typically redirecting a popup to the IdP. |
| /handler/frame | Receives callback/auth result and posts a message back to the frontend window. |
| /refresh | Refreshes or checks the provider session per supported capability. |
| /logout | Handles provider/session logout per implementation. |

Example checking the GitHub flow in development:

```bash
curl -i "http://localhost:7007/api/auth/github/start?env=development"
```

When configured properly, the start endpoint typically returns HTTP 302 with a `Location` header pointing to the login provider. The callback URL must match the GitHub OAuth app settings.

These endpoints are an intentional public-facing surface of the authentication protocol. They do not require users to already possess a Backstage bearer token prior to signing in; the auth backend still enforces origin, state, redirect URI, callback, and provider checks. Never treat the browser reachability of auth endpoints as justification for exempting business APIs from authentication.

Do not add broad `unauthenticated` policies across `/api/auth` when the auth backend already manages its own flows. Keep provider configurations and security controls aligned with auth backend documentation.

## 6. Exempting Specific Routes with `addAuthPolicy`

### 6.1. When Is Exemption Needed?

Some routes must be reachable before users sign in or by probes lacking Backstage credentials. Examples:

- A minimal plugin health endpoint.
- An endpoint returning public metadata without internal data.
- A webhook endpoint with its own verification mechanism such as an HMAC signature.
- Static assets intentionally published publicly by a plugin.

Plugins must explicitly declare exemptions via `httpRouter.addAuthPolicy()`. This policy applies only within that plugin's router scope.

### 6.2. Example Declaring a Public Health Endpoint

```ts
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';
import { Router } from 'express';

export const inventoryPlugin = createBackendPlugin({
  pluginId: 'inventory',
  register(env) {
    env.registerInit({
      deps: {
        httpRouter: coreServices.httpRouter,
      },
      async init({ httpRouter }) {
        const router = Router();

        router.get('/health', (_req, res) => {
          res.status(200).json({ status: 'ok' });
        });

        httpRouter.use(router);

        httpRouter.addAuthPolicy({
          path: '/health',
          allow: 'unauthenticated',
        });
      },
    });
  },
});
```

With `pluginId` set to `inventory`, the full URL is:

```text
/api/inventory/health
```

`path` in `addAuthPolicy` is **relative to the plugin router**, not the full URL including `/api/<plugin-id>`. It must match the path registered on the Express router, including parameter placeholders if present.

For example, if the route is `/public/:id`, the policy must use the same pattern:

```ts
httpRouter.addAuthPolicy({
  path: '/public/:id',
  allow: 'unauthenticated',
});
```

Do not declare `/api/inventory/public/:id` here because the framework manages the plugin prefix.

### 6.3. Unauthenticated Does Not Mean Unvalidated Input

When a route sets `allow: 'unauthenticated'`, anonymous requests reach the handler. The plugin bears full responsibility for all remaining controls:

- Return only genuinely public data.
- Validate path parameters, query strings, bodies, and content types.
- Restrict HTTP methods; do not expose POST/DELETE unnecessarily.
- Apply appropriate rate limiting to mitigate spam and denial-of-service.
- Never return stack traces, internal details, or user data.
- For webhooks, verify signatures, timestamps, replay protection, and sender origin.
- If the route calls external systems, use backend-scoped credentials with minimal permissions.

Never exempt routes that read internal entities, trigger deployments, provision cloud resources, or alter user permissions merely to make frontend calls convenient.

## 7. `user-cookie` Is Not Anonymous

Backstage supports certain cookie-based access flows. Plugins can declare:

```ts
httpRouter.addAuthPolicy({
  path: '/static/:id',
  allow: 'user-cookie',
});
```

`user-cookie` permits requests using limited-access user credentials issued via cookies. Requests remain tied to a user identity; they do not become anonymous requests.

When the handler reads credentials, it must allow limited access:

The example below assumes `httpAuth` was injected from `coreServices.httpAuth` during plugin initialization.

```ts
router.get('/static/:id', async (req, res) => {
  const credentials = await httpAuth.credentials(req, {
    allow: ['user'],
    allowLimitedAccess: true,
  });

  // Use verified credentials to process the request.
  res.status(200).end();
});
```

If a plugin calls `auth.authenticate()` directly on limited tokens, `allowLimitedAccess: true` must also be enabled via the appropriate API. Do not enable this option on regular routes lacking cookie-based access requirements.

| Policy | Requires Backstage User Identity? | Allows Credential-Less Requests? | Purpose |
| --- | --- | --- | --- |
| Default | Valid user or service credential | No | Standard plugin APIs |
| unauthenticated | No | Yes | Intentional public/anonymous endpoints |
| user-cookie | User identity via limited cookie token | No | Specific routes served via cookie access |

## 8. Proxy Endpoints and `dangerously-allow-unauthenticated`

The proxy backend has its own credential configuration in `app-config.yaml`. By default, proxy endpoints require Backstage user or service credentials. Options include:

- `require`: requires Backstage credentials; does not forward them upstream.
- `forward`: requires Backstage credentials and forwards them upstream per configuration.
- `dangerously-allow-unauthenticated`: allows calling the proxy without Backstage credentials.

Example endpoint reading only public status data:

```yaml
proxy:
  endpoints:
    /public-status:
      target: https://status.example.org/api
      credentials: dangerously-allow-unauthenticated
      allowedMethods:
        - GET
```

The full proxy path is typically:

```text
/api/proxy/public-status
```

Setting `dangerously-allow-unauthenticated` stops the Backstage proxy from blocking anonymous callers to the upstream target. The upstream service may still apply its own authentication, but Backstage cannot be relied upon to block callers in this configuration.

Enable only necessary HTTP methods, prefer `GET` for public data, and avoid forwarding `Authorization` headers without an explicit need. Avoid creating public proxies to internal APIs, admin endpoints, or mutating systems.

If `backend.auth.dangerouslyDisableDefaultAuthPolicy` is enabled, proxy credential settings no longer protect endpoints as they do under the default policy; the proxy behaves like anonymous-allowed endpoints. Never enable the global bypass to accommodate a single proxy route.

## 9. Disabling the Default Auth Policy Globally

Backstage provides the setting:

```yaml
backend:
  auth:
    dangerouslyDisableDefaultAuthPolicy: true
```

When enabled, the backend stops blocking credential-less requests at the default auth policy layer; requests reach plugins as unauthenticated. Individual handlers, permission policies, and custom middleware may still reject requests, but the default safety net is disabled.

The prefix `dangerously` highlights the risk level. Migration documentation also notes that this mechanism is slated for eventual removal and recommends migrating to the new auth service with per-route policies.

Never use this setting to:

- Make every endpoint work with unauthenticated `curl` calls.
- Work around auth errors in an unmigrated plugin.
- Allow the frontend to call internal APIs without designing permissions.
- Replace user/service token configuration for backend-to-backend calls.

If a legacy plugin has not declared needed policies, upgrade/migrate the plugin or install a module adding narrow policies for that plugin. Keep the default auth policy active across the entire new backend.

## 10. External Service Tokens Are Not Unauthenticated Endpoints

An external CI/CD system, webhook processor, or script may need to call the Backstage backend. Instead of opening an anonymous route, issue a **static external access token** via `backend.auth.externalAccess`.

Example:

```yaml
backend:
  auth:
    externalAccess:
      - type: static
        options:
          token: ${CICD_EVENTS_TOKEN}
          subject: cicd-system
        accessRestrictions:
          - plugin: events
```

Caller sends the token:

```bash
curl -i \
  -H "Authorization: Bearer <CICD_EVENTS_TOKEN>" \
  http://localhost:7007/api/events/http/incoming
```

This is still a request authenticated with a **service credential**, not an anonymous request. `accessRestrictions` confines the token to the designated plugin. Without restrictions, an access method can gain broad access across plugins; always set explicit restrictions.

Tokens must be sufficiently long, stored in a secret manager/CI secret store, never committed to repositories, omitted from logs, and covered by rotation/revocation procedures. Issue separate tokens per caller or workload for clean auditing.

## 11. Auditing the Default Auth Policy in Practice

Never read `app-config.yaml` alone and assume which endpoints are public. Inspect plugin code, proxy config, backend type, and live HTTP responses.

### 11.1. Searching Configurations Affecting Auth Policy

From the root of the Backstage repository, search with:

```bash
rg -n "addAuthPolicy|dangerouslyDisableDefaultAuthPolicy|dangerously-allow-unauthenticated|user-cookie|externalAccess" .
```

Results reveal:

- Which plugins call `addAuthPolicy`.
- Which routes allow `unauthenticated`.
- Which routes use `user-cookie`.
- Whether global configuration disables the default auth policy.
- Which proxy endpoints are marked `dangerously-allow-unauthenticated`.
- Where external access tokens and access restrictions are configured.

Inspect each match alongside its route handler. Seeing `addAuthPolicy` alone is insufficient; verify the plugin-relative path, full URL, HTTP methods, and data returned by the handler.

### 11.2. Building an Endpoint Inventory Table

Record at minimum these columns:

| Field | What to Record |
| --- | --- |
| Plugin/root service | `catalog`, `auth`, `proxy`, root health, or internal plugin. |
| HTTP method | `GET`, `POST`, `PUT`, `DELETE`, etc. |
| Relative path | E.g., `/health`, `/static/:id`, `/entities`. |
| Full URL | E.g., `/api/inventory/health`. |
| Auth policy | Default, `unauthenticated`, `user-cookie`, proxy credentials. |
| Allowed callers | User, service, cookie-based user, anonymous, or health probe. |
| Data/action | Public status, entity metadata, task creation, resource mutation. |
| Additional controls | Permissions, HMAC, rate limit, validation, network restrictions. |
| Owner | Team responsible for maintaining the endpoint and policy. |

### 11.3. Testing Requests Without Credentials

Suppose the `inventory` plugin has:

- `GET /health` declared `unauthenticated`.
- `GET /items` using the default auth policy.

Test:

```bash
curl -i http://localhost:7007/api/inventory/health
curl -i http://localhost:7007/api/inventory/items
```

Expected results in the example:

| Request | Expected Outcome |
| --- | --- |
| /api/inventory/health | HTTP 200 if the handler is healthy. |
| /api/inventory/items | HTTP 401 when sent without credentials and default auth policy is active. |

HTTP 401 indicates the request is unauthenticated. HTTP 403 typically indicates the request passed authentication partly or fully but was denied by downstream permissions or policies; read the response body and backend logs to confirm.

### 11.4. Testing with User/Service Credentials

With a valid token from a sign-in flow or external access config, send:

```bash
curl -i \
  -H "Authorization: Bearer <BACKSTAGE_TOKEN>" \
  http://localhost:7007/api/inventory/items
```

The default auth policy accepts valid user and service credentials. Afterward, the plugin may still enforce permission checks and business logic. Therefore, a valid token does not guarantee HTTP 200.

Never record real tokens in documentation, shared shell history, or CI logs. When sharing examples, use placeholders like `<BACKSTAGE_TOKEN>`.

### 11.5. Checking Root Health and Auth Providers

```bash
curl -i http://localhost:7007/.backstage/health/v1/liveness
curl -i http://localhost:7007/.backstage/health/v1/readiness
curl -i "http://localhost:7007/api/auth/github/start?env=development"
```

Root health endpoints typically return HTTP 200 when the backend reaches the corresponding state. The Auth start endpoint works only when the `github` provider is installed and configured; a redirect response shows the start flow was handled. If the provider is unconfigured, inspect Auth backend logs rather than treating it as a default auth policy bug.

### 11.6. Testing Outside Local Environments

When running behind an ingress, reverse proxy, or API gateway, test both paths:

1. Calling the backend service directly inside the internal network.
2. Calling through the portal's public URL.

If results differ, the ingress/gateway layer may be adding Basic Auth, an OIDC proxy, IP allowlists, or path rewrites. Document which layer enforces each control so you do not mistake gateway behavior for a Backstage plugin policy.

## 12. Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Plugin API request returns 401 even though handler has no auth middleware | New backend default auth policy is protecting the route. | Supply a user/service token or declare a narrow policy if the route genuinely needs public access. |
| `/health` route still returns 401 | `addAuthPolicy` not called, wrong path, or policy attached to another plugin. | Check `pluginId`, relative path, and actual route. |
| Policy declared yet public URL returns 401 | `/api/<plugin-id>` prefix mistakenly included in policy or route pattern mismatch. | Use the exact Express router path without the plugin prefix. |
| Request with token still returns 401 | Invalid/expired token, wrong issuer/key, or limited-access token. | Obtain a fresh token, verify principal type and auth config; allow limited tokens only on `user-cookie` routes. |
| Request with token returns 403 | Denied by permission policy or plugin logic. | Inspect permission policy, ownership, and plugin logs. |
| Kubernetes health probe fails | Probe hits `/api/<plugin>/health` mistakenly, wrong port/path, or readiness reports unready. | Use default root health paths or match actual endpoint; inspect readiness payload. |
| OAuth login fails to start | Provider not installed/configured, missing client ID/secret, or wrong environment. | Check provider module, environment variables, `auth.providers`, and backend logs. |
| Auth callback fails with origin/redirect error | `app.baseUrl`, callback URL, or allowed origin mismatch. | Align frontend/backend URLs and OAuth redirect URI; avoid broad wildcards. |
| Proxy endpoint previously worked, now returns 401 | Newer proxy requires credentials by default. | Supply user/service token or configure `dangerously-allow-unauthenticated` only for truly public endpoints. |
| Static token rejected | Token not loaded, wrong header, or access restriction excludes target plugin. | Check `backend.auth.externalAccess`, secret injection, and plugin restrictions. |
| Every route allows unauthenticated requests | `dangerouslyDisableDefaultAuthPolicy: true` or a proxy layer bypassing checks. | Check config and ingress; restore default policy and add per-route exemptions. |
| Cookie route returns limited-access error | Policy not set to `user-cookie` or handler missing `allowLimitedAccess`. | Align policy and credential reading for the cookie flow. |

## 13. Hands-On Exercise: Auditing Public Endpoints for DEVOPS_BACKSTAGE

### Prompt

An internal **DEVOPS_BACKSTAGE** portal runs the new backend with:

1. Root health checks for Kubernetes readiness/liveness.
2. An `inventory` plugin serving asset catalog data.
3. The `auth` plugin providing GitHub sign-in.
4. A proxy endpoint calling a public status service.
5. A CI pipeline needing to send events to the Events plugin.

Build an endpoint inventory, determine which routes require user/service tokens vs. public access, and verify the configuration does not inadvertently widen anonymous access.

### Step 1. Identify Endpoints

| Endpoint | Expected Caller | Policy / Mechanism |
| --- | --- | --- |
| /.backstage/health/v1/liveness | Liveness probe | Root Health endpoint |
| /.backstage/health/v1/readiness | Readiness probe | Root Health endpoint |
| /api/inventory/items | Portal users or backend services | Default auth policy |
| /api/inventory/health | Health probe if plugin needs its own endpoint | `unauthenticated` for that exact path |
| /api/auth/github/start | Browser initiating login | Auth provider protocol |
| /api/auth/github/handler/frame | OAuth callback | Auth provider protocol |
| /api/proxy/public-status | Browser reading public status | `dangerously-allow-unauthenticated`, GET only |
| /api/events/http/incoming | CI pipeline | Static service token, restricted to `events` plugin |

### Step 2. Declare the Plugin Health Route

In the `inventory` plugin, create a handler returning minimal status and declare:

```ts
httpRouter.addAuthPolicy({
  path: '/health',
  allow: 'unauthenticated',
});
```

Never exempt `/items`, `/admin`, `/sync`, or the entire router just to make a health probe work.

### Step 3. Configure a Restricted Public Proxy

```yaml
proxy:
  endpoints:
    /public-status:
      target: https://status.example.org/api
      credentials: dangerously-allow-unauthenticated
      allowedMethods:
        - GET
```

Verify the upstream returns only public data and does not receive sensitive browser credential headers.

### Step 4. Issue a Service Token for the Pipeline

```yaml
backend:
  auth:
    externalAccess:
      - type: static
        options:
          token: ${CICD_EVENTS_TOKEN}
          subject: devops-ci
        accessRestrictions:
          - plugin: events
```

The pipeline sends the token in the `Authorization` header. Verify the token cannot access any other plugin.

### Step 5. Test

- Call both root health endpoints without a token.
- Call `/api/inventory/health` without a token and confirm HTTP 200.
- Call `/api/inventory/items` without a token and confirm HTTP 401.
- Call `/api/inventory/items` with a valid user/service token and confirm it passes authentication.
- Open GitHub sign-in and confirm the auth redirect/callback flow succeeds.
- Call the status proxy with GET and no token; test POST and confirm the method is restricted.
- Call the Events plugin with the static token; try the same token on another plugin and confirm rejection.

### Completion Criteria

- [ ] Able to explain the default auth policy and its scope.
- [ ] Distinguish root health endpoints from plugin health routes.
- [ ] Identify plugin routes exempted via `addAuthPolicy`.
- [ ] Distinguish `unauthenticated` from `user-cookie`.
- [ ] Recognize auth provider endpoints and the auth backend's role.
- [ ] Distinguish public proxy endpoints from service token endpoints.
- [ ] Confirm global `dangerouslyDisableDefaultAuthPolicy` is not enabled in production.
- [ ] Produce an endpoint inventory table and corresponding test results.

### Self-Check Questions

**1. In the new backend, do plugin routes allow anonymous requests by default?**

No. The default auth policy requires valid user or service credentials unless a route explicitly declares another policy.

**2. Which URL does `httpRouter.addAuthPolicy` with path `/health` and `allow: 'unauthenticated'` open?**

It opens the `/health` route relative to the plugin router. If the plugin ID is `inventory`, the full URL is `/api/inventory/health`.

**3. Does `user-cookie` mean no authentication is required?**

No. Requests still require a valid user cookie / limited-access credential. Handlers must allow limited access when reading credentials.

**4. Is the root readiness endpoint a route of the Catalog plugin?**

No. `/.backstage/health/v1/readiness` is a backend-level endpoint of the Root Health Service.

**5. Is a static token for CI unauthenticated?**

No. A static external token is a service credential. Callers must still present the token and can be restricted to a single plugin.

**6. Should `dangerouslyDisableDefaultAuthPolicy: true` be set to fix 401 errors?**

No. Identify which specific endpoints need public access and declare narrow policies for them; keep the rest protected by default.

## References

- [Backstage — Http Router Service](https://backstage.io/docs/backend-system/core-services/http-router/): default auth policy, `addAuthPolicy`, `unauthenticated`, and `user-cookie`.
- [Backstage — Auth Service](https://backstage.io/docs/backend-system/core-services/auth/): user/service credentials, limited-access tokens, and auth service.
- [Backstage — Migrating to New Auth Services](https://backstage.io/docs/tutorials/auth-service-migration/): secure-by-default backend, global bypass, and plugin migration.
- [Backstage — Root Health Service](https://backstage.io/docs/backend-system/core-services/root-health/): liveness/readiness endpoints and health responses.
- [Backstage — Root Http Router Service](https://backstage.io/docs/backend-system/core-services/root-http-router/): root routes and health router placement.
- [Backstage — Contributing New Auth Provider Modules](https://backstage.io/docs/auth/add-auth-provider/): provider start, callback, refresh, and logout endpoints.
- [Backstage — Troubleshooting Auth](https://backstage.io/docs/auth/troubleshooting/): checking sign-in flows and provider endpoints.
- [Backstage — Proxying](https://backstage.io/docs/plugins/proxying/): credential modes and public proxy endpoints.
- [Backstage — Service to Service Auth](https://backstage.io/docs/auth/service-to-service-auth/): service credentials and static external access tokens.
- [Backstage — Threat Model](https://backstage.io/docs/overview/threat-model/): protection boundaries of authentication and frontend exposure.

## Conclusion

In the new Backstage backend, the default auth policy requires valid user or service credentials on plugin routes. Exemptions must be understood at the proper layer: Root Health Service provides backend-level readiness/liveness; Auth backend exposes login protocol routes; plugins can declare `unauthenticated` or `user-cookie` for specific paths; proxies have dedicated public modes; and CI systems should use restricted service tokens. Inventorying and testing each endpoint keeps **DEVOPS_BACKSTAGE**'s public surface minimal while ensuring health probes, sign-in, and automated integrations work reliably.
