# Calling Other Plugins Using API Protocols and Appropriate Authentication

## 1. Lesson Objectives

Backend plugins in Backstage are designed as independent services. Each plugin exposes an API, and other plugins call that API over the network. Even when multiple plugins are installed inside the same backend process, they must never invoke each other's internal functions directly, import each other's routers, or access each other's databases. Communicating via APIs preserves responsibility boundaries, enables deploying plugins across separate backend nodes, and allows changing topology without modifying caller business logic.

To call another backend plugin properly, a caller needs two pieces of information: the target plugin's address and credentials accepted by the target plugin. Backstage provides `DiscoveryService` to resolve base URLs and `AuthService` to issue service-to-service tokens. When handling an incoming HTTP request, `HttpAuthService` extracts verified credentials so the caller can make downstream calls on behalf of the original user or service.

This lesson belongs to the **Plugin backend** chapter of the **DEVOPS_BACKSTAGE** module. The module builds a developer portal combining Software Catalog, ownership metadata, Software Templates, and TechDocs; backend plugins integrate DevOps systems to aggregate data and serve APIs to the frontend. After this lesson, you will be able to:

- Explain why backend plugins communicate over network APIs rather than direct code calls.
- Distinguish a plugin's internal base URL from its external base URL.
- Use `DiscoveryService` to locate the target plugin's address.
- Use `HttpAuthService` to extract credentials from the incoming request.
- Use `AuthService` to mint a token targeting the right `targetPluginId`.
- Choose between calling on behalf of a user and calling with the plugin's own service credentials.
- Send tokens in the HTTP Authorization header and process responses.
- Design endpoints that accept requests from other plugins using `httpAuth.credentials`.
- Distinguish authentication from authorization.
- Call the Catalog API or internal plugin APIs using REST/JSON.
- Distinguish plugin-to-plugin auth from third-party API authentication and external callers.
- Handle timeouts, upstream errors, retries, pagination, logging, and testing.

## 2. Communication Model Between Backend Plugins

### 2.1. Plugins Are Independent Services

Each backend plugin has its own plugin ID, API, and data/logic. Backstage treats each plugin as a service boundary; plugins communicate only via network calls. A default project may run many plugins in a single backend, yet retains the same communication model as when splitting them into separate backends.

This provides several advantages:

- **Isolation**: plugins do not depend on another plugin's internal implementation or database schema.
- **Deployment flexibility**: plugins can be placed on separate backend nodes or services.
- **Clear contracts**: API requests and responses can be versioned, tested, and documented.
- **Controlled access**: plugins identify callers and decide which operations are permitted.
- **Replaceability**: internal implementations can evolve as long as the API contract stays compatible.

Do not import another plugin's router, service implementation, or internal repository to call directly. If you need to share types or API clients, use a node library package designed as a client for the target plugin's API.

### 2.2. Components of a Cross-Plugin Call

| Component | Role |
| --- | --- |
| Caller plugin | Plugin initiating the request |
| Target plugin | Plugin receiving the request, e.g. `catalog` |
| API contract | HTTP method, path, query, body, and response schema |
| Discovery service | Resolves the target plugin's internal base URL |
| HTTP auth service | Extracts verified credentials from incoming requests |
| Auth service | Issues a plugin request token whose audience is the target plugin |
| HTTP client | Sends the request, commonly using `fetch` |
| Permission policy | Decides which operations the caller is permitted to perform |

Basic flow:

```mermaid
sequenceDiagram
    participant U as User / Scheduler
    participant A as Caller plugin
    participant D as DiscoveryService
    participant H as AuthService
    participant B as Target plugin
    U->>A: Request or job
    A->>H: Obtain credentials / mint token
    H-->>A: Token for target plugin
    A->>D: getBaseUrl(targetPluginId)
    D-->>A: Internal base URL
    A->>B: HTTP request + Bearer token
    B->>B: Verify token and authorize action
    B-->>A: JSON response / HTTP error
    A-->>U: Processed result
```

In a request chain initiated by a user, the caller should preserve the original identity by creating an on-behalf-of token. For background jobs initiated by the plugin itself, the caller uses its own service credentials.

## 3. Finding Target Plugin Addresses with DiscoveryService

### 3.1. Do Not Hard-Code URLs

A plugin's API address can vary across local development, staging, production, reverse proxies, or when split into separate backends. Do not manually construct URLs like `/api/<pluginId>` in business logic.

`DiscoveryService` provides two methods:

- `getBaseUrl(pluginId)`: returns the internal HTTP base URL for communication between backend plugins.
- `getExternalBaseUrl(pluginId)`: returns the external HTTP base URL reachable from the frontend or external systems, such as callback/webhook URLs.

When one backend plugin calls another backend plugin, use `getBaseUrl`. Depending on topology, this may resolve to an internal URL such as `http://10.1.2.3/api/catalog`.

### 3.2. Declaring the Dependency

In the New Backend System, a plugin declares `coreServices.discovery` in `registerInit`:

```ts
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';

export default createBackendPlugin({
  pluginId: 'service-health',
  register(env) {
    env.registerInit({
      deps: {
        discovery: coreServices.discovery,
      },
      async init({ discovery }) {
        const catalogUrl = await discovery.getBaseUrl('catalog');
        // Use catalogUrl when preparing requests to Catalog.
      },
    });
  },
});
```

This only demonstrates declaring the service dependency. When making real API calls, resolve the URL right before each request.

### 3.3. Resolving the URL Immediately Before Each Call

`getBaseUrl` should be called right before every request rather than stored once when initializing an API client. Discovery may return different addresses across calls to support flexible routing.

```ts
const catalogBaseUrl = await discovery.getBaseUrl('catalog');

const response = await fetch(
  `${catalogBaseUrl}/entities/by-name/component/default/payments-api`,
);
```

Do not cache `catalogBaseUrl` indefinitely in a singleton when routing can change. You may cache business data or query results under a dedicated strategy, following the application's caching and invalidation policies.

### 3.4. When to Use External Base URLs

`getExternalBaseUrl` is for URLs that must be reached from outside the backend, such as generating webhook callback URLs or links that an external CI/CD system calls. It is not the default choice for calls between two backend plugins within the same system.

## 4. Plugin-to-Plugin Authentication with AuthService

### 4.1. Plugin Request Tokens

`AuthService` creates tokens intended for calls to a specific backend plugin via `getPluginRequestToken`. Tokens are scoped to `targetPluginId`, allowing the system to verify the intended receiving plugin.

Credentials used in a call may represent:

- The original user who sent the request to the caller plugin.
- A plugin's service principal.
- Another service identity already authenticated by Backstage.

The Backend System securely supports plugin-to-plugin auth by default. Plugins using `auth` and `httpAuth` issue self-signed tokens; the receiving plugin verifies tokens using the caller's public key set. Under default configuration, you do not need to create separate shared API keys per plugin.

### 4.2. Calling on Behalf of a User

When a caller handles a user's HTTP request and needs to call another plugin, extract credentials from the request with `httpAuth.credentials(req)` and issue an on-behalf-of token:

```ts
const callerCredentials = await httpAuth.credentials(req);

const { token } = await auth.getPluginRequestToken({
  onBehalfOf: callerCredentials,
  targetPluginId: 'catalog',
});
```

This preserves the original request's principal across the request chain. The target plugin can distinguish user vs. service callers and enforce corresponding permission checks.

Prefer this pattern whenever an incoming request carries credentials. Never mint the caller's own service token if the operation must reflect the user's identity.

### 4.3. Calling with the Plugin's Own Service Credentials

A background task or scheduled job with no incoming user request can call using the plugin's own service identity:

```ts
const { token } = await auth.getPluginRequestToken({
  onBehalfOf: await auth.getOwnServiceCredentials(),
  targetPluginId: 'catalog',
});
```

The target plugin sees the caller as a service principal. Service permissions must be designed around the job's purpose and the receiving plugin's policy.

Never use service credentials to bypass user permissions. If an operation is performed at a user's request, forward the incoming request's credentials.

### 4.4. Do Not Store or Reuse Tokens

Tokens issued by `getPluginRequestToken` are time-limited. Mint the token immediately before sending the request and attach it to that request. Never persist tokens in a database, long-lived cache, config, or singleton.

If multiple endpoints are called within a single short-lived request flow, only reuse a token within the scope of that flow if appropriate for its lifetime; in standard implementations, minting a fresh token right before each call is simpler and safer.

### 4.5. Sending the Token in the Authorization Header

Send the token verbatim as a Bearer token:

```ts
const response = await fetch(targetUrl, {
  headers: {
    Authorization: `Bearer ${token}`,
    Accept: 'application/json',
  },
});
```

Do not modify the token, decode and re-sign it yourself, place it in query strings, or log it. HTTPS/TLS must be enabled on traffic traversing untrusted networks.

### 4.6. Legacy Examples Using TokenManager

Some legacy plugins or guides use `TokenManager` and `tokenManager.getToken()`. In current Core Backend Services, Token Manager is deprecated; new code should use `AuthService` to mint tokens and `HttpAuthService` to extract request credentials. When upgrading legacy plugins, migrate both dependency injection and principal selection to these two services rather than just renaming variables.

## 5. Combining DiscoveryService, AuthService, and HTTP Clients

### 5.1. Complete Example: Service Health Calling Catalog

Suppose the `service-health` plugin needs to read a Component entity from Catalog to fetch its owner, lifecycle, and annotations. The Catalog API provides:

`GET /entities/by-name/{kind}/{namespace}/{name}`

The plugin must declare dependencies on `auth`, `discovery`, `httpAuth`, and `httpRouter`. The snippet below illustrates a route reading an entity on behalf of the original caller:

```ts
import { Router } from 'express';
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';

export default createBackendPlugin({
  pluginId: 'service-health',
  register(env) {
    env.registerInit({
      deps: {
        auth: coreServices.auth,
        discovery: coreServices.discovery,
        httpAuth: coreServices.httpAuth,
        httpRouter: coreServices.httpRouter,
      },
      async init({ auth, discovery, httpAuth, httpRouter }) {
        const router = Router();

        router.get('/catalog/:namespace/:name', async (req, res, next) => {
          try {
            const credentials = await httpAuth.credentials(req);

            const { token } = await auth.getPluginRequestToken({
              onBehalfOf: credentials,
              targetPluginId: 'catalog',
            });

            const baseUrl = await discovery.getBaseUrl('catalog');
            const namespace = encodeURIComponent(req.params.namespace);
            const name = encodeURIComponent(req.params.name);

            const response = await fetch(
              `${baseUrl}/entities/by-name/component/${namespace}/${name}`,
              {
                headers: {
                  Authorization: `Bearer ${token}`,
                  Accept: 'application/json',
                },
              },
            );

            if (!response.ok) {
              res.status(response.status).json({
                error: 'Catalog request failed',
              });
              return;
            }

            const entity = await response.json();
            res.json(entity);
          } catch (error) {
            next(error);
          }
        });

        httpRouter.use(router);
      },
    });
  },
});
```

In this example:

1. `httpAuth.credentials(req)` extracts the verified credentials of the request to `service-health`.
2. `auth.getPluginRequestToken` issues a token with `targetPluginId: 'catalog'`.
3. `discovery.getBaseUrl('catalog')` resolves Catalog's internal URL.
4. The caller invokes the Catalog REST API with the Bearer token.
5. The response is returned to `service-health`'s client.

This example focuses on the communication flow. Real plugins must add input validation, response schemas, logging, timeouts, error mapping, and business permission checks.

### 5.2. Limiting Retrieved Data

Do not load entire entities or unnecessary fields. The Catalog API supports queries, filters, field selection, and pagination. For example, to retrieve a list of production services:

The snippet below uses service credentials, suitable for scheduled indexing initiated by the plugin. If the call runs inside a user request handler, replace token generation with `httpAuth.credentials(req)` passed as `onBehalfOf`.

```ts
const query = new URLSearchParams({
  filter: 'kind=component,spec.type=service',
  fields: 'kind,metadata.name,metadata.namespace,spec.owner,spec.lifecycle',
  limit: '50',
});

const { token } = await auth.getPluginRequestToken({
  onBehalfOf: await auth.getOwnServiceCredentials(),
  targetPluginId: 'catalog',
});

const baseUrl = await discovery.getBaseUrl('catalog');

const response = await fetch(
  `${baseUrl}/entities/by-query?${query.toString()}`,
  {
    headers: {
      Authorization: `Bearer ${token}`,
      Accept: 'application/json',
    },
  },
);
```

For large datasets, continue paging using the cursor in `pageInfo.nextCursor`. Never set unbounded limits or load every entity into memory just to filter on the caller side.

### 5.3. Separating API Clients from Route Handlers

When multiple routes or services call the same target plugin, encapsulate the calls in a dedicated client. The client can receive required services via dependency injection and expose domain methods such as `getEntity`, `listComponents`, or `getDeployment`.

The client must still call `discovery.getBaseUrl` right before each request and mint tokens matching each request's credentials. Never bind user credentials onto a shared singleton across requests.

A well-designed client should:

- Hide HTTP paths and query construction from route handlers.
- Define TypeScript types for requests and responses.
- Check status codes and parse responses safely.
- Support timeouts and cancellation.
- Never log tokens or sensitive payloads.
- Have unit tests mocking `DiscoveryService`, `AuthService`, and HTTP responses.

## 6. Receiving and Handling Requests in the Target Plugin

### 6.1. Backend Framework Authenticates Requests

In the New Backend System, the HTTP router applies a default auth policy so requests to backend plugins must carry valid credentials. The backend framework verifies tokens before handlers run. Plugins do not need to manually parse Bearer headers or decode JWTs.

When a handler needs to identify the caller, use `httpAuth.credentials(req)`:

```ts
router.get('/details', async (req, res) => {
  const credentials = await httpAuth.credentials(req);

  if (auth.isPrincipal(credentials, 'user')) {
    // credentials is narrowed to the user principal.
    res.json({
      callerType: 'user',
      userRef: credentials.principal.userEntityRef,
    });
    return;
  }

  res.json({
    callerType: 'service',
  });
});
```

By default, `httpAuth.credentials(req)` accepts user and service credentials and rejects limited-access credentials. If an endpoint serves only one principal type, pass `allow` to restrict access and narrow TypeScript types. Enable limited access only for special cookie flows where genuinely required.

### 6.2. Authentication Differs from Authorization

Authentication answers "who is calling?". Authorization answers "what is this caller permitted to do on which resource?".

A valid token does not automatically grant permission to read all entities, trigger all Scaffolder actions, or modify production config. The receiving plugin must check:

- Whether the principal is a user or a service.
- Whether the user holds the required business permissions.
- Whether the service caller sits within the endpoint's trust boundary.
- Whether the permission policy permits the action.
- Whether the requested entity/resource belongs to the caller's scope.
- Whether external systems enforce additional permissions.

In particular, service credentials do not imply administrator privileges. Grant service principals permissions tailored to their exact use case and restrict their operations.

### 6.3. Preserving User Permissions

If `service-health` receives a request from a user and calls `catalog` on-behalf-of that user, Catalog can evaluate its policy against the original principal. Never replace user credentials with the caller's service identity unless the operation is truly service-initiated.

When a caller has no incoming user request, a service principal is appropriate. When the target plugin needs a user's ownership claims, it can invoke `UserInfoService` once credentials are verified as a user principal.

## 7. Distinguishing Internal Calls, External Callers, and Third-Party Systems

### 7.1. Plugin-to-Plugin

This is the flow between two Backstage backend plugins:

- Use `DiscoveryService.getBaseUrl(targetPluginId)`.
- Use `AuthService.getPluginRequestToken`.
- Send the token in `Authorization: Bearer`.
- The target plugin verifies the token through the Backend System.
- No custom per-plugin static API keys are needed in standard configurations.

### 7.2. External Callers Calling into Backstage

CI/CD webhooks, administrative scripts, or external systems cannot use the internal plugin-to-plugin token flow. For external callers, Backstage provides `backend.auth.externalAccess`, supporting static tokens or JWKS tokens.

Example static token permitting CI/CD to call only the `events` plugin:

```yaml
backend:
  auth:
    externalAccess:
      - type: static
        options:
          token: ${CICD_TOKEN}
          subject: cicd-system-completion-events
        accessRestrictions:
          - plugin: events
```

Tokens must have high entropy, be stored in a secret manager, and be sent over HTTPS. `subject` identifies the external caller. Always configure `accessRestrictions`; without restrictions, an external access entry may be able to invoke any plugin and action allowed by policy. You can further restrict by permission name or permission attributes when the permission framework is enabled.

JWKS is appropriate when the external caller issues JWTs and Backstage must verify tokens against a public key set. Configure the exact issuer, algorithm, and audience. Never use long-lived static tokens for human users when a proper identity mechanism exists.

### 7.3. Backend Plugins Calling Third-Party Systems

When the target is GitHub, GitLab, Jira, Kubernetes, or an external API, `targetPluginId` is not that system's name. Plugin-to-plugin tokens are exclusively for Backstage backend plugins.

For external services, use the authentication mechanism required by the target API:

- OAuth access tokens or provider-specific auth APIs.
- Personal access tokens or application tokens stored on the backend.
- Workload identity or cloud IAM.
- Backstage integration configuration.
- The Connections framework when the plugin supports the corresponding connection type.

The Connections framework allows declaring endpoints/credentials in root configuration and scoping connections by plugin ID. For example, a GitHub connection can use a read-only token and be visible only to the Catalog plugin. This isolates credentials across plugins, though it does not replace the permission framework or permissions enforced by GitHub.

### 7.4. Authentication Mechanism Selection Table

| Caller | Target | Appropriate Mechanism |
| --- | --- | --- |
| Backend plugin | Backstage backend plugin | DiscoveryService + AuthService plugin request token |
| Backend plugin handling a user request | Backstage backend plugin | httpAuth.credentials(req) + AuthService on-behalf-of |
| Scheduler/background job | Backstage backend plugin | AuthService with getOwnServiceCredentials |
| CI/CD or webhook | Backstage backend plugin | externalAccess static/JWKS and accessRestrictions |
| Backend plugin | GitHub/GitLab/Jira/Kubernetes | OAuth, integration credentials, cloud identity, or Connections |
| Browser frontend | Backstage backend plugin | Fetch API/Backstage user token via frontend auth flow |

## 8. Designing API Contracts Between Plugins

### 8.1. Use Clear Protocols and Formats

HTTP/REST with JSON is the standard choice for backend plugin APIs. A contract should define:

- HTTP methods and resource paths.
- Request path parameters, query parameters, and body.
- Response schemas, status codes, and error formats.
- Accepted authentication principals.
- Required permissions.
- Pagination, sorting, and filtering.
- Versioning and compatibility guarantees.

Example deployment status read API:

```text
GET /api/deployments/entities/component/default/payments-api

200 OK
Content-Type: application/json

{
  "entityRef": "component:default/payments-api",
  "status": "healthy",
  "environment": "production",
  "lastUpdated": "2026-11-30T10:30:00Z"
}
```

Never let callers access the target plugin's database or internal models. API responses should expose only the data callers actually need.

### 8.2. Versioning and Compatibility

When evolving an API, maintain backward compatibility for existing callers whenever possible:

- Add optional fields instead of renaming active fields.
- Do not change the semantics of enums or statuses already consumed by callers.
- Version endpoints or schemas for breaking changes.
- Publish an OpenAPI spec when multiple teams integrate.
- Write contract tests between client and server.
- Track callers still using older API versions before deprecation.

Even when two plugins live in the same repository, that does not remove the need for stable API contracts. They may be deployed at different times or run on separate backend nodes.

### 8.3. Avoiding Circular Calls and Long Dependency Chains

Design a directed, acyclic call graph. For example, `service-health` calls `catalog`, and `catalog` does not call back into `service-health` within the same flow. If A calls B and B calls A, the system risks infinite loops, logical deadlocks, or hard-to-debug request chains.

Avoid excessively long synchronous call chains. If coordination across many systems or long-running work is needed, prefer asynchronous jobs, events, or stateful workflows instead of holding HTTP requests open.

## 9. Timeouts, Errors, and Retries

### 9.1. Per-Request Timeouts

Never let calls to another plugin wait indefinitely. Set timeouts matching the target API's SLA:

```ts
const response = await fetch(targetUrl, {
  headers: {
    Authorization: `Bearer ${token}`,
    Accept: 'application/json',
  },
  signal: AbortSignal.timeout(5000),
});
```

Select timeouts based on realistic latency and the overall request budget. If a caller invokes multiple upstream dependencies, total wait time must stay within limits accepted by the frontend or gateway.

### 9.2. Classifying Upstream Errors

| HTTP Status / Error | Typical Meaning | Handling |
| --- | --- | --- |
| 400 | Request violates schema or parameters | Fix inputs and contract alignment |
| 401 | Missing, expired, or invalid token | Mint a fresh token and check auth chain |
| 403 | Caller lacks sufficient permissions | Check principal and permission policy |
| 404 | Plugin, route, or entity does not exist | Check plugin ID, path, and entity reference |
| 409 | Business state conflict | Inspect response and resolve conflict |
| 429 | Rate limited | Respect Retry-After and cap retries |
| 5xx | Target plugin or its dependency failed | Bounded retry if the operation is safe |
| Timeout/network | No response within deadline | Check discovery, DNS, network, and health |

Never return raw upstream stack traces or sensitive upstream details to the frontend. Log correlation ID, target plugin, endpoint, and status code; strip Bearer tokens and secrets.

### 9.3. Bounded Retries

Retry only when errors may be transient and the operation is safe to repeat. GET requests are generally safer to retry than POST/PUT/DELETE. For write requests, require idempotency keys or contracts guaranteeing no duplicate side effects.

A retry policy should define:

- Maximum retry attempts.
- Exponential backoff with jitter.
- Respecting `Retry-After` headers when present.
- Never retrying infinitely or hammering the target plugin simultaneously.
- Never blindly retrying 400/401/403 responses.
- Recording metrics for retry counts and upstream failure rates.

### 9.4. Circuit Breakers and Bulkheads

For critical or high-traffic APIs, a circuit breaker can temporarily halt calls to a failing target plugin when error rates exceed a threshold. A bulkhead limits concurrent requests to a dependency so failure in one plugin does not exhaust resources across the entire backend.

These are application-level resilience patterns; choose libraries and settings fitting your project runtime. Do not write a naive circuit breaker merely to mask API errors.

## 10. Logging, Metrics, and Security

### 10.1. Logging

Call logs should record:

- Caller plugin ID and target plugin ID.
- HTTP method and route template.
- Processing duration.
- Status code and error classification.
- Correlation/request ID if present.
- Retry attempt count.

Never log:

- Bearer tokens or refresh tokens.
- API keys, passwords, or private keys.
- The `Authorization` header.
- Payloads containing secrets or unnecessary personal data.
- Full external response bodies if they may contain sensitive info.

### 10.2. Metrics and Tracing

Track request counts, latency, error rates, timeouts, and retries per target plugin. If tracing is enabled, propagate trace context across HTTP clients via Backstage's tracing mechanism to follow requests from frontend through callers to target plugins.

A useful dashboard shows p50/p95/p99 latency, 4xx/5xx rates, timeout counts, in-flight requests, and dependency availability.

### 10.3. Protecting Credentials

- Mint tokens just in time for the exact target plugin.
- Never persist tokens in config or databases.
- Never convert user tokens into service tokens when user context must be preserved.
- Never share credentials across plugins without justification.
- Use least-privilege service principals.
- Use HTTPS/TLS for network calls.
- Manage keys and secrets via a secret manager.
- Rotate keys with overlap windows when needed.
- Restrict external access by plugin and permission.
- Never disable the default auth policy in production.

`backend.auth.dangerouslyDisableDefaultAuthPolicy: true` removes backend protection against unauthenticated requests. It is not a fix for 401/403 errors and should never be enabled to simplify plugin communication.

## 11. Key Configuration and Special Deployment Topologies

### 11.1. Default Mechanism

Plugin-to-plugin auth defaults to Backstage-managed token signing and verification. Under standard deployments, you do not need to provision static keys per plugin.

### 11.2. Static Keys for Special Topologies

Certain topologies—such as workers running against a read-only database replica—may require a static key store instead of the default public-key scheme. In those setups, configure the same key set across participating nodes and establish a rotation procedure.

This is a specialized deployment option. Never use static keys simply to simplify API calls in an ordinary Backstage deployment.

### 11.3. Key Rotation

When using static keys:

- The first key in the configuration signs new tokens.
- Subsequent keys remain accepted for verification during transition.
- Prepend the new key to the list and keep the old key during the overlap window.
- Remove the old key once all nodes have adopted the new key and old tokens have expired.
- Restrict read access to private keys and keep keys out of source control.

## 12. Testing Plugin-to-Plugin Calls

### 12.1. Unit Testing the Caller

Mock `DiscoveryService`, `AuthService`, and the HTTP client to verify:

- The caller requests the correct target plugin ID.
- Request credentials are forwarded for on-behalf-of calls.
- Background jobs use own service credentials.
- Discovery URL is resolved right before the request.
- The token is sent in the Bearer Authorization header.
- Error statuses and timeouts map to appropriate domain errors.
- Tokens and secrets never appear in logs.

### 12.2. Integration Testing Two Plugins

Run both caller and target in a test backend or integration environment. Verify:

1. The target plugin registers its routes and auth policy.
2. The caller resolves the internal URL.
3. A token is issued for the exact target plugin.
4. The target successfully verifies the token.
5. User/service principals are preserved accurately.
6. Permissions are evaluated properly.
7. Response schemas match the contract.
8. Invalid tokens, insufficient permissions, or unavailable targets produce expected errors.

### 12.3. Testing Failure Modes

At minimum, test:

- Target plugin returning 401, 403, 404, and 500.
- Target plugin failing to respond within timeout.
- Discovery service failing to locate target.
- Target plugin deployed on a separate backend.
- Expired token or wrong audience.
- Caller user lacking permission to read an entity.
- Background service principal denied unauthorized operations.
- External caller permitted only for plugins listed in access restrictions.

## 13. Troubleshooting

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `getBaseUrl` cannot find plugin | Wrong plugin ID or plugin not registered | Verify actual plugin ID and backend topology |
| URL is valid but returns 404 | Wrong path or API prefix | Check the target plugin's API contract |
| Target returns 401 | Missing Bearer token, expired token, or wrong audience | Mint a fresh token with the exact `targetPluginId` |
| Target returns 403 | Valid principal but lacks permission | Inspect permission policy and service/user principal |
| Plugin token verification error | Inconsistent public key discovery or key store | Inspect auth configuration and inter-node connectivity |
| Works locally but fails in production | Different discovery topology, proxy, TLS, or network | Use discovery service and check internal endpoints and certs |
| Requests hang or run slowly | Missing timeout or slow dependency | Add timeouts and monitor upstream latency |
| Retries amplify load | Unbounded retries or missing backoff | Bound retries and use exponential backoff with jitter |
| User turns into a service | Caller used `getOwnServiceCredentials` in a user flow | Use `httpAuth.credentials(req)` and on-behalf-of |
| API call succeeds but data denied | Authentication succeeded while authorization failed | Inspect permissions and resource-level access |
| CI/CD call to plugin gets 401 | Using internal plugin token flow for an external caller | Configure externalAccess static/JWKS |
| GitHub API rejects plugin token | Confusing Backstage plugin tokens with GitHub tokens | Use OAuth, integration credentials, or Connections |
| Old token causes intermittent failures | Token cached and reused past expiration | Mint a new token right before each request |
| Cyclic plugin dependency | A calls B and B calls back into A | Design a one-way call graph or use workflows/events |

## 14. Hands-on Exercise: Service Health Reading Entities from Catalog

### Context

The Platform Engineering team is building the `service-health` plugin to aggregate service status. The plugin must read entity metadata from the Software Catalog before querying deployment data. Catalog may live in the same backend or in a separate backend service in production.

### Implementation Steps

1. Identify the caller plugin ID as `service-health` and target as `catalog`.
2. Identify the required Catalog API, e.g. `GET /entities/by-name/{kind}/{namespace}/{name}`.
3. Declare dependencies on `coreServices.discovery`, `coreServices.auth`, `coreServices.httpAuth`, and `coreServices.httpRouter`.
4. Create a route accepting entity namespace and name.
5. Extract incoming credentials via `httpAuth.credentials(req)`.
6. Issue a plugin request token with `onBehalfOf` set to those credentials and `targetPluginId: 'catalog'`.
7. Resolve the URL via `discovery.getBaseUrl('catalog')` immediately before the request.
8. Send the GET request with the Bearer token and process the JSON response.
9. Verify Catalog returns the expected entity and required fields.
10. Test with an unauthorized user to confirm authorization is preserved across the call chain.
11. Add a scheduled task listing entities; in that flow, use `auth.getOwnServiceCredentials()`.
12. Set timeouts, handle 401/403/404/5xx, and write logs without tokens.
13. Mock DiscoveryService/AuthService in unit tests.
14. Run an integration test with Catalog running in a separate backend.
15. Document the API contract, accepted principals, timeouts, and error handling.

### Completion Criteria

- Caller does not import Catalog's code directly or access Catalog's database.
- Internal URLs are resolved through DiscoveryService.
- Tokens are minted for the exact target plugin.
- User requests preserve user credentials; background tasks use service credentials.
- Tokens are never stored or logged.
- Target plugin authenticates callers and enforces authorization.
- API responses adhere to schemas and errors are handled cleanly.
- Appropriate timeouts and retry policies are configured.
- Unit and integration tests cover happy paths and key failure modes.
- Access permissions and API contracts are documented.

### Self-Check Questions

1. Why should two backend plugins in the same process still communicate over network APIs?
2. How does DiscoveryService differ from manually concatenating /api/pluginId?
3. When do you use getBaseUrl vs. getExternalBaseUrl?
4. What is the purpose of targetPluginId in getPluginRequestToken?
5. Why must user-initiated requests use httpAuth.credentials(req)?
6. When should auth.getOwnServiceCredentials() be used?
7. Why should plugin request tokens not be persisted?
8. Which service does the target plugin use to read caller credentials?
9. How does authentication differ from authorization?
10. Why cannot a plugin-to-plugin token replace a GitHub token?
11. Which mechanism is required for external CI/CD systems calling Backstage?
12. Why are timeouts, bounded retries, and idempotency needed for upstream requests?

## 15. Principles for Safe and Operable Cross-Plugin Calls

- Call backend plugins over network APIs; never import the target plugin's internal implementation.
- Use DiscoveryService to resolve internal base URLs.
- Resolve the URL right before each request.
- Use AuthService to mint tokens scoped to the exact targetPluginId.
- In user requests, forward credentials via httpAuth.credentials(req).
- In background jobs, use auth.getOwnServiceCredentials().
- Never store or log tokens.
- Send tokens in the Authorization Bearer header.
- Target plugins use httpAuth.credentials when inspecting the principal.
- Enforce authorization independently per operation and resource.
- Distinguish plugin-to-plugin auth, external caller auth, and third-party API credentials.
- Enforce timeouts, bounded retries, pagination, and error mapping.
- Monitor latency, error rates, and request chains.
- Maintain API contracts, versioning, and integration tests.
- Never disable the default auth policy to work around authentication failures.

## References

- [Backstage — Backend Plugins](https://backstage.io/docs/backend-system/architecture/plugins/): plugin boundaries and network communication rules.
- [Backstage — Discovery Service](https://backstage.io/docs/backend-system/core-services/discovery/): resolving internal and external base URLs by plugin ID.
- [Backstage — Auth Service](https://backstage.io/docs/backend-system/core-services/auth/): minting request tokens and handling credentials.
- [Backstage — Http Auth Service](https://backstage.io/docs/backend-system/core-services/http-auth/): extracting credentials from HTTP requests.
- [Backstage — Service to Service Auth](https://backstage.io/docs/auth/service-to-service-auth/): plugin-to-plugin auth, static keys, external static/JWKS tokens, and access restrictions.
- [Backstage — Core Backend Service APIs](https://backstage.io/docs/backend-system/core-services/): catalog of core services and service dependencies.
- [Backstage — Software Catalog API](https://backstage.io/docs/features/software-catalog/software-catalog-api/): REST endpoints, entity queries, and pagination.
- [Backstage — Connections Concepts](https://backstage.io/docs/backend-system/core-services/connections/concepts/): connection config, auth methods, and plugin scoping for external services.
- [Backstage — Auth Service Migration](https://backstage.io/docs/tutorials/auth-service-migration/): migrating from TokenManager to AuthService.
