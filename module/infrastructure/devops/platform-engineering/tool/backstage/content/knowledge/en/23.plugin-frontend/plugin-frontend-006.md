# Calling Backends via Discovery, Fetch, and Utility APIs

## 1. Purpose of Frontend-Backend Communication

Frontend plugins often need to read or update data provided by backend plugins: deployment statuses, Software Catalog details, pipeline history, security scan results, or data from internal systems. To do this reliably, a plugin must discover which endpoint serves the backend, send requests using Backstage's authentication mechanism, and expose a reusable API interface.

Backstage provides three components commonly used together:

- **Discovery API** resolves the base URL of a backend plugin by plugin ID. The frontend does not hard-code hostnames or assume the backend runs on the same origin.
- **Fetch API** wraps the standard Fetch API, integrating Backstage behaviors such as authentication when needed and supporting versioned plugin routing.
- **Utility API** packages a TypeScript contract along with its implementation so components and other plugins can use it without coupling directly to HTTP details.

In the **DEVOPS_BACKSTAGE** module, a typical example is a frontend card calling a backend plugin to get Argo CD or CI status for a Component. The card simply calls a method like `getDeploymentStatus(entityRef)`; the API client handles endpoint lookup, request dispatch, response validation, and error translation.

## 2. Choosing the Right Way to Call a Service

Before writing code, identify where the API resides and who should hold credentials:

| Scenario | Approach | When appropriate |
| --- | --- | --- |
| Backend plugin of the same Backstage app | Discovery API + Fetch API | Frontend calls an endpoint exposed by a backend plugin |
| Another backend plugin in the same Backstage deployment | Discovery API + Fetch API | Plugin needs to read another plugin's API via public backend routes |
| External service supporting CORS and user authentication | Fetch API calling directly | Users authenticate directly against the external service |
| External service without CORS or needing proxying | Backstage Proxy + Discovery API + Fetch API | Only controlled HTTP forwarding is needed |
| External service requiring secret credentials or business logic | Custom backend plugin | Backend holds secrets, checks permissions, and calls upstream |
| Multiple components sharing one client | Utility API | Want a stable interface that is easy to mock and swap implementations |

Discovery and Fetch do not replace a backend plugin. They handle routing and dispatching requests from the frontend. If a request requires a secret API key, service-to-service privileges, or business validation, place that logic in the backend.

## 3. General Communication Flow

~~~mermaid
flowchart LR
    UI[React component] --> U[Utility API / API client]
    U --> D[Discovery API]
    D --> URL[Backend base URL]
    U --> F[Fetch API]
    URL --> F
    F --> AUTH[Backstage auth behavior]
    AUTH --> BE[Backstage backend plugin]
    BE --> UP[Database / external service]
    UP --> BE
    BE --> F
    F --> U
    U --> UI
~~~

Components do not need to know backend hostnames, reverse proxy setups, or internal tokens. The API client receives Utility APIs via dependency injection and uses them as needed.

## 4. What Are API Refs and Utility APIs?

A Utility API is a TypeScript interface accessed through an API reference (`ApiRef`). The `ApiRef` identifies the contract; the actual implementation is provided by a plugin or the app.

| Component | Role |
| --- | --- |
| API interface | Declares the methods and types consumers may call |
| API Ref | Identifies the API and lets the framework resolve the implementation |
| API factory/extension | Creates the implementation along with required dependencies |
| `useApi` | Retrieves the implementation inside a React component |
| `DiscoveryApi` | Resolves backend base URLs by plugin ID |
| `FetchApi` | Sends HTTP requests using Backstage mechanisms |

An API client can switch from calling an internal backend to using a proxy or a mock without modifying consuming components, as long as the implementation still satisfies the interface.

## 5. Discovery API on the Frontend

The frontend Discovery API provides the method:

~~~ts
getBaseUrl(pluginId: string): Promise<string>
~~~

Example call:

~~~ts
const baseUrl = await discoveryApi.getBaseUrl('deployment');
~~~

The return value is the base URL of the `deployment` backend plugin without a trailing `/`. In a simple deployment, the URL might look like `/api/deployment`; in environments with reverse proxies, split backends, or custom routing, the URL may differ.

**Call `getBaseUrl` right before each request.** Do not resolve the URL once when initializing the API client and cache it indefinitely. Discovery may apply dynamic routing and return the appropriate endpoint at request time.

The plugin ID must match the `pluginId` registered by the backend plugin. For example, if the backend plugin has `pluginId: 'deployment'`, the frontend looks it up via `getBaseUrl('deployment')`.

## 6. Fetch API on the Frontend

The Fetch API is a wrapper around `fetch`:

~~~ts
const response = await fetchApi.fetch(url, {
  method: 'GET',
});
~~~

The Fetch API can automatically attach Backstage authentication info when a request requires auth. Therefore, when calling a Backstage backend plugin, you normally do not need to read identity manually and construct an `Authorization` header.

The Fetch API still returns a `Response`. Consumers must check `response.ok`, parse the body according to content type, and handle errors. `fetch` does not automatically reject the Promise just because the server returns HTTP 400, 401, 403, or 500.

Some Fetch API versions also support `plugin://<pluginId>/<path>` URLs and resolve them automatically via Discovery API. Check the API reference for your pinned version before using this form; calling `getBaseUrl` explicitly followed by `fetchApi.fetch` keeps the routing flow clear in examples and easier to debug.

## 7. Calling the Backend Directly from a React Component

Example of a Component page fetching deployment status from a backend plugin with ID `deployment`:

~~~tsx
import { useEffect, useState } from 'react';
import {
  discoveryApiRef,
  fetchApiRef,
  useApi,
} from '@backstage/core-plugin-api';

type DeploymentStatus = {
  entityRef: string;
  application: string;
  syncStatus: 'Synced' | 'OutOfSync' | 'Unknown';
  healthStatus: 'Healthy' | 'Progressing' | 'Degraded' | 'Unknown';
};

export function DeploymentStatusCard({
  entityRef,
}: {
  entityRef: string;
}) {
  const discoveryApi = useApi(discoveryApiRef);
  const fetchApi = useApi(fetchApiRef);
  const [status, setStatus] = useState<DeploymentStatus>();
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string>();

  useEffect(() => {
    let cancelled = false;

    async function load() {
      setLoading(true);
      setError(undefined);

      try {
        const baseUrl = await discoveryApi.getBaseUrl('deployment');
        const query = new URLSearchParams({ entityRef });
        const response = await fetchApi.fetch(
          baseUrl + '/deployments?' + query.toString(),
        );

        if (!response.ok) {
          throw new Error(
            'Deployment API returned HTTP ' + response.status,
          );
        }

        const result = (await response.json()) as DeploymentStatus;
        if (!cancelled) {
          setStatus(result);
        }
      } catch (cause) {
        if (!cancelled) {
          setError(
            cause instanceof Error ? cause.message : 'Unable to load status',
          );
        }
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    }

    load();
    return () => {
      cancelled = true;
    };
  }, [discoveryApi, fetchApi, entityRef]);

  if (loading) return <p>Loading deployment status...</p>;
  if (error) return <p role="alert">{error}</p>;
  if (!status) return <p>No deployment data available.</p>;

  return (
    <section>
      <h3>{status.application}</h3>
      <p>Sync: {status.syncStatus}</p>
      <p>Health: {status.healthStatus}</p>
    </section>
  );
}
~~~

This example follows the Classic Frontend System. The component manages loading, error, empty, and success states; the effect uses a cancellation flag to avoid updating state after unmounting or switching entities. In real applications, use a shared API client and schema validation instead of repeating HTTP logic across components.

## 8. Building a Shared API Client

First, define the API contract:

~~~ts
export type DeploymentStatus = {
  entityRef: string;
  application: string;
  syncStatus: string;
  healthStatus: string;
  revision: string;
};

export interface DeploymentApi {
  getStatus(entityRef: string): Promise<DeploymentStatus>;
}
~~~

The API interface describes only domain operations. It does not expose the Discovery API, Fetch API, or backend URLs to consuming components.

Implementation using Discovery and Fetch:

~~~ts
// Depend only on the two methods needed by the API client.
// These structural types work with refs from both Classic and New Frontend Systems.
type BackendDiscovery = {
  getBaseUrl(pluginId: string): Promise<string>;
};

type BackstageFetch = {
  fetch(input: RequestInfo | URL, init?: RequestInit): Promise<Response>;
};

export class DeploymentApiClient implements DeploymentApi {
  constructor(
    private readonly discoveryApi: BackendDiscovery,
    private readonly fetchApi: BackstageFetch,
  ) {}

  async getStatus(entityRef: string): Promise<DeploymentStatus> {
    const baseUrl = await this.discoveryApi.getBaseUrl('deployment');
    const query = new URLSearchParams({ entityRef });
    const response = await this.fetchApi.fetch(
      baseUrl + '/deployments?' + query.toString(),
    );

    if (!response.ok) {
      throw new Error(
        'Failed to read deployment status: HTTP ' + response.status,
      );
    }

    const body: unknown = await response.json();
    return body as DeploymentStatus;
  }
}
~~~

This example uses a type cast to keep focus on the call flow. A production client should validate `body` with a runtime schema such as Zod or an equivalent validator; TypeScript type assertions do not verify actual JSON from the server.

## 9. Registering a Utility API in the Classic Frontend System

In the Classic Frontend System, create an API Ref and register a factory inside the plugin:

~~~ts
import {
  createApiRef,
  createApiFactory,
  createPlugin,
  discoveryApiRef,
  fetchApiRef,
} from '@backstage/core-plugin-api';

export const deploymentApiRef =
  createApiRef<DeploymentApi>({
    id: 'plugin.deployment.service',
  });

export const deploymentPlugin = createPlugin({
  id: 'deployment',
  apis: [
    createApiFactory({
      api: deploymentApiRef,
      deps: {
        discoveryApi: discoveryApiRef,
        fetchApi: fetchApiRef,
      },
      factory: ({ discoveryApi, fetchApi }) =>
        new DeploymentApiClient(discoveryApi, fetchApi),
    }),
  ],
});
~~~

Once registered, components in the app can retrieve the API:

~~~tsx
import { useApi } from '@backstage/core-plugin-api';
import { deploymentApiRef } from '../api';

export function DeploymentPanel({ entityRef }: { entityRef: string }) {
  const deploymentApi = useApi(deploymentApiRef);
  // Call deploymentApi.getStatus(entityRef) inside an effect or query hook.
  return <div>Deployment panel</div>;
}
~~~

`ApiRef` IDs should follow the `plugin.<plugin-id>.<api-name>` convention. APIs shared with other plugins should be exported from a `-react` package or appropriate public package so consumers do not import from implementation packages.

## 10. Registering a Utility API in the New Frontend System

The New Frontend System uses `@backstage/frontend-plugin-api`, `ApiBlueprint`, and `coreApis`. The API contract can be exported from a `-react` package:

~~~ts
import { createApiRef } from '@backstage/frontend-plugin-api';

export const deploymentApiRef =
  createApiRef<DeploymentApi>().with({
    id: 'plugin.deployment.client',
  });
~~~

The plugin provides the implementation via an API extension:

~~~tsx
import {
  ApiBlueprint,
  coreApis,
  createFrontendPlugin,
} from '@backstage/frontend-plugin-api';
import { deploymentApiRef } from '@internal/plugin-deployment-react';

const deploymentApi = ApiBlueprint.make({
  name: 'client',
  params: defineParams =>
    defineParams({
      api: deploymentApiRef,
      deps: {
        discoveryApi: coreApis.discovery,
        fetchApi: coreApis.fetch,
      },
      factory: ({ discoveryApi, fetchApi }) =>
        new DeploymentApiClient(discoveryApi, fetchApi),
    }),
});

export default createFrontendPlugin({
  pluginId: 'deployment',
  extensions: [deploymentApi],
});
~~~

When the plugin is installed in the app, the framework initializes API extensions and dependencies in order. Components consume the API using `useApi(deploymentApiRef)` from `@backstage/frontend-plugin-api`.

In the New Frontend System, prefer `coreApis.discovery`, `coreApis.fetch`, `coreApis.config`, `coreApis.identity`, and `coreApis.toast`. Standalone core refs in `@backstage/frontend-plugin-api`, such as `discoveryApiRef`, are marked deprecated in current documentation; API refs from `@backstage/core-plugin-api` remain part of the Classic Frontend System.

## 11. When Should You Use a Utility API?

Calling Discovery and Fetch directly inside a component works for small, one-off requests. Package them into a Utility API when:

- Multiple components or multiple plugins need to call the same backend.
- Multiple endpoints and mapping/error-handling logic exist.
- You need to swap between direct backend calls, a proxy, or mocks without changing consumers.
- You want to reuse the client across multiple extensions.
- You want to test components with a small mock API.
- You need to keep the domain contract stable while the backend implementation evolves.

For example, the API can expose `getStatus`, `getHistory`, and `retryDeployment` rather than letting every component construct URLs and choose HTTP methods independently. For write actions such as retry or deploy, the backend must still check permissions and target-system authorization.

## 12. Using the Fetch API with Backstage Proxy

The proxy is suitable when an upstream API already exists but lacks CORS support, is reachable only from the backend network, or requires routing headers. Configure the proxy in `app-config.yaml`:

Ensure the backend has mounted the proxy plugin. In default apps, this plugin is usually already present; if not, register it in `packages/backend/src/index.ts`:

~~~ts
backend.add(import('@backstage/plugin-proxy-backend'));
~~~

~~~yaml
proxy:
  endpoints:
    /deployment-service:
      target: https://deployment-api.sandbox.example.test/v1
      credentials: require
      allowedMethods:
        - GET
~~~

Frontend requests go to the proxy route served by the Backstage backend:

~~~ts
const proxyBaseUrl = await discoveryApi.getBaseUrl('proxy');
const response = await fetchApi.fetch(
  proxyBaseUrl + '/deployment-service/status',
);
~~~

The proxy is mounted under `/api/proxy`. Once the Discovery API returns the `proxy` plugin's base URL, the client simply appends the route declared in `proxy.endpoints`.

`credentials: require` enforces that requests carry Backstage user or service credentials; this is the safe default. `allowedMethods: ['GET']` restricts the proxy to read operations. If POST/PUT/DELETE is needed, enable specific methods only after evaluating permissions and impact.

## 13. Limitations and Risks of the Proxy

The proxy merely forwards requests; it does not understand per-user business permissions in the upstream system. In particular, if a shared `Authorization` header is configured in the proxy, every user allowed to call the proxy route risks sharing that credential.

Principles:

- Do not place secrets in the frontend or Catalog entities.
- Do not inject broad-privilege credentials through the proxy just so browsers can call an API.
- Restrict `allowedMethods` and `allowedHeaders`.
- Do not forward cookies or internal identity headers if upstream does not need them.
- Do not set `credentials: dangerously-allow-unauthenticated` on sensitive endpoints.
- Do not forward Backstage tokens to upstream services unless upstream is designed to verify those tokens.
- If upstream requires service credentials or per-user authorization logic, build a dedicated backend plugin.

By default, Backstage Proxy forwards only safe headers; sensitive headers like `Authorization` must be explicitly permitted via `allowedHeaders`. Review this configuration as a security boundary.

## 14. When Do You Need a Dedicated Backend Plugin?

Build a backend plugin if requests require any of the following:

- Holding API keys, client secrets, or service account credentials.
- Calling multiple upstream APIs and aggregating results.
- Enforcing permission policies, ownership checks, or tenant isolation.
- Validating inputs and gating write actions.
- Caching, retries, rate limiting, or audit logging.
- Transforming upstream data into a stable response contract.

For example, the frontend calls `GET /api/deployment/deployments?entityRef=component:default/payments-api`; the backend reads the Catalog entity, verifies the user is authorized to view it, retrieves deployment mappings from config, and calls Argo CD with a server-side service credential. The browser receives only authorized data, never the Argo CD token.

## 15. Backend Plugins and Authenticated Routes

New Backend System backend plugins register routes via `coreServices.httpRouter`. Backend routes are protected by authentication by default; only genuinely public endpoints, such as health checks containing no sensitive data, should allow unauthenticated access.

Simple route example:

~~~ts
import { coreServices, createBackendPlugin } from '@backstage/backend-plugin-api';
import { Router } from 'express';

export default createBackendPlugin({
  pluginId: 'deployment',
  register(env) {
    env.registerInit({
      deps: {
        httpRouter: coreServices.httpRouter,
        logger: coreServices.logger,
      },
      async init({ httpRouter, logger }) {
        const router = Router();

        router.get('/health', (_req, res) => {
          logger.info('Deployment plugin health check');
          res.json({ status: 'ok' });
        });

        router.get('/deployments', async (_req, res) => {
          // Replace with a service implementing validation, authz, and upstream client.
          res.json({ items: [] });
        });

        httpRouter.use(router);
      },
    });
  },
});
~~~

This is an illustrative skeleton. Real routes must validate query/body inputs, authenticate principals, verify permissions, handle errors, and scope returned data. Do not treat the presence of a Backstage token as proof that a user may read every deployment.

## 16. Backend-to-Backend Discovery Service

The backend Discovery Service differs from the frontend Discovery API. A backend plugin receives the service via dependency injection:

~~~ts
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';

export default createBackendPlugin({
  pluginId: 'deployment',
  register(env) {
    env.registerInit({
      deps: {
        discovery: coreServices.discovery,
        auth: coreServices.auth,
      },
      async init({ discovery, auth }) {
        const catalogUrl = await discovery.getBaseUrl('catalog');
        // Use catalogUrl and auth right before calling the Catalog backend.
      },
    });
  },
});
~~~

`getBaseUrl(pluginId)` returns an internal base URL suitable for service-to-service communication inside the backend deployment. `getExternalBaseUrl(pluginId)` returns an externally reachable URL, e.g., when providing callback or webhook URLs. Do not use external URLs for internal calls when internal URLs are appropriate.

Like the frontend Discovery API, call the Discovery Service right before each request rather than storing the base URL permanently in a singleton client. Discovery may route differently when backends are split across multiple deployments.

## 17. Service-to-Service Authentication Between Backend Plugins

Discovery only locates endpoints; it does not grant access. Backend-to-backend requests require appropriate tokens. In the New Backend System, use `coreServices.auth` to issue a plugin request token and pass it in the `Authorization` header.

Example of a background task calling Catalog using the plugin's own identity:

In the plugin `init` above, inject `coreServices.auth`; if the request executes inside an Express handler on behalf of a user, also inject `coreServices.httpAuth` to extract credentials from the incoming request.

~~~ts
const { token } = await auth.getPluginRequestToken({
  onBehalfOf: await auth.getOwnServiceCredentials(),
  targetPluginId: 'catalog',
});

const catalogUrl = await discovery.getBaseUrl('catalog');
const response = await fetch(catalogUrl + '/entities/by-query', {
  headers: {
    Authorization: 'Bearer ' + token,
  },
});
~~~

If the request runs inside a handler on behalf of a user, obtain credentials from the request via `httpAuth.credentials(req)` and pass them to `onBehalfOf`. This preserves caller identity and permissions across plugin boundaries.

Do not store or reuse plugin request tokens. Call `getPluginRequestToken` right before each request because tokens expire and are scoped to a specific target plugin. Never disable default backend authentication globally just to make requests pass.

## 18. Commonly Used Utility APIs

Backstage provides numerous Utility APIs for plugins to interact with the framework:

| Utility API | Purpose | Example |
| --- | --- | --- |
| Discovery | Resolve backend base URLs | Calling `catalog`, `deployment`, or `proxy` plugins |
| Fetch | Send HTTP requests with Backstage behavior | Calling backend APIs |
| Config | Read frontend-exposed configuration | Titles, non-secret feature config |
| Identity | Read logged-in user identity/profile and Backstage token | Displaying user context or authenticated flows |
| Permission | Check user permissions on actions/resources | Hiding/disabling denied actions |
| Error | Forward errors to centralized error handling | Reporting unexpected API failures |
| Toast | Display brief notifications | Confirming save success/failure |
| Storage | Persist client-side state by bucket | Saving filters or UI preferences |
| Analytics | Record usage events | Tracking deployment panel opens |

Only read configuration intended to be publicly exposed to the frontend. Never put API keys, database passwords, or backend secrets under frontend-accessible config keys.

## 19. Using useApi and Handling Optional APIs

In React components, `useApi(apiRef)` is the standard way to consume a Utility API:

~~~tsx
import { useApi, coreApis } from '@backstage/frontend-plugin-api';

export function AppTitle() {
  const configApi = useApi(coreApis.config);
  return <h1>{configApi.getString('app.title')}</h1>;
}
~~~

`useApi` assumes the API is registered. If the API Ref cannot be resolved, the hook throws. For genuinely optional APIs, the New Frontend System provides `useApiHolder`; check whether the API exists before using it.

When catching errors to detect an unprovided API, only catch `NotImplementedError` using `NotImplementedError.is(error)`. Do not catch all exceptions and assume the API is absent, as that can swallow initialization errors or React Promise suspension.

## 20. Managing HTTP Responses and Errors

The API client should consistently map HTTP responses to data or errors:

| HTTP status | Common meaning | UI handling |
| --- | --- | --- |
| 200–299 | Request succeeded | Parse and validate response |
| 400 | Invalid input/query | Show message or highlight input to fix |
| 401 | Unauthenticated or expired credentials | Prompt re-authentication per auth flow |
| 403 | Authenticated but unauthorized | Show access-denied message |
| 404 | Resource does not exist or out of access scope | Empty/not-found state |
| 409 | State conflict | Prompt refresh or resolve conflict |
| 429 | Rate limit exceeded | Back off and show retry guidance |
| 5xx | Backend/upstream error | Show retryable error, record correlation ID |

Do not surface raw stack traces or internal response bodies in the UI. The API client can create errors carrying safe status and messages; components decide how to display them via error states, the Error API, or the Toast API.

## 21. Pagination, Timeouts, Cancellation, and Retries

A simple request can become problematic when a plugin loads thousands of Applications or calls slow upstreams. Client design should:

- Use pagination or cursors for large lists.
- Enforce sensible timeouts and support `AbortSignal` when components unmount or queries change.
- Avoid duplicate requests caused by React re-renders; use effects/query libraries with explicit dependencies.
- Apply bounded retries for transient errors and idempotent requests.
- Never auto-retry write operations such as deploy, delete, or retry job without an idempotency key.
- Cache data with appropriate TTLs and invalidate after mutations.
- Cancel in-flight requests when users switch entities or filters.

Discovery base URLs should be resolved right before each request. Business data may be cached by entity and time, but do not confuse caching results with caching backend URLs.

## 22. Security When Calling Backends and External APIs

Frontend code is downloaded to the browser and inspectable by users. Therefore:

- Never embed API keys, client secrets, service tokens, or shared credentials in the frontend.
- Use the Fetch API for requests to Backstage backends so auth behavior applies.
- The backend must validate authentication, authorization, and inputs; hiding UI buttons is not a security boundary.
- Use the backend proxy only for tightly restricted endpoints and methods.
- If upstream requires secret credentials, prefer a custom backend plugin.
- Validate entity references, URLs, query params, and path parameters before use.
- Never allow the backend to fetch arbitrary user-supplied URLs; prevent SSRF.
- Scope returned data by user/ownership/tenant.
- Never log tokens, cookies, `Authorization` headers, or sensitive payloads.
- Use HTTPS/TLS with proper trust stores; never disable certificate verification in production.

If the frontend sends requests directly to a third-party API, upstream must support CORS and per-user authentication. Never ship service credentials to the browser to bypass CORS.

## 23. Testing Utility APIs and API Clients

Backstage provides `mockApis` in `@backstage/frontend-test-utils`. You can mock the Discovery API and pass implementations into `renderInTestApp`:

~~~tsx
import { renderInTestApp, mockApis } from '@backstage/frontend-test-utils';
import { screen } from '@testing-library/react';

it('loads deployment data through the API client', async () => {
  const discovery = mockApis.discovery.mock({
    getBaseUrl: async pluginId =>
      'http://backstage.test/api/' + pluginId,
  });

  const fetch = mockApis.fetch.mock({
    fetch: async () =>
      new Response(
        JSON.stringify({
          entityRef: 'component:default/payments-api',
          application: 'payments-api',
          syncStatus: 'Synced',
          healthStatus: 'Healthy',
          revision: 'abc123',
        }),
        {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        },
      ),
  });

  await renderInTestApp(<DeploymentStatusCard entityRef="component:default/payments-api" />, {
    apis: [discovery, fetch],
  });

  expect(await screen.findByText('Synced')).toBeInTheDocument();
});
~~~

This example illustrates supplying mock APIs; depending on your `mockApis.fetch` version, you may need to configure handlers or mock implementations according to current types. Beyond the happy path, test discovery rejections, fetch network errors, HTTP 401/403/404/500, malformed JSON schemas, and slow responses.

For shared API clients, create a dedicated mock matching the client interface so component tests do not depend on HTTP. Use MSW or a backend test harness for integration tests to verify real requests, headers, routes, and response contracts.

## 24. Troubleshooting

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| `getBaseUrl` returns wrong URL | Wrong plugin ID or misconfigured discovery/reverse proxy | Compare against backend `pluginId` and actual routing |
| Frontend receives 404 | Backend plugin unregistered or wrong path | Check backend entrypoint and routes |
| Frontend receives 401 | Missing Backstage credentials or expired session | Use Fetch API; check auth state and backend auth policy |
| Frontend receives 403 | Authenticated user denied by permission policy | Check backend permissions and resource ownership |
| Native `fetch` works but `fetchApi` differs | Auth/protocol middleware or differing URL | Check URL, headers, and Fetch API version |
| External API blocked by CORS | Upstream disallows Backstage origin | Configure proper CORS or use proxy/backend plugin |
| Proxy returns 401 | Endpoint requires Backstage credentials | Check `credentials` setting and request auth |
| Proxy upstream returns 403 | Wrong upstream credentials or service permissions | Check upstream policy, `allowedHeaders`, `allowedMethods` |
| POST request loses body | Proxy consumed request body before forwarding | Check `proxy.reviveConsumedRequestBodies` and `Content-Type` |
| Utility API fails to resolve | Factory/extension unregistered or wrong `ApiRef` ID | Check plugin feature, extensions, and API ownership |
| `useApi` throws | No implementation registered in app | Check the plugin providing the API and app feature list |
| UI stuck loading forever | Promise never settles or error path fails to update state | Check network, timeouts, and `finally` handling |
| Backend-to-backend receives 401 | Missing service token or wrong target plugin ID | Use `auth.getPluginRequestToken` with the right target |
| Backend token expired | Token cached/reused | Obtain a fresh token right before every request |
| Calling wrong backend instance | URL cached too early or hard-coded | Resolve discovery right before each request |

Investigation order should be **plugin ID -> Discovery URL -> request path -> Fetch/auth -> backend route -> permission -> upstream/proxy -> response parsing/UI state**. Retain request IDs and correlation IDs to correlate frontend, backend, and upstream logs.

## 25. Practice Lab

Build a Deployment panel for Component `payments-api` in DEVOPS_BACKSTAGE:

1. Create a backend plugin with ID `deployment` and a route reading deployment status.
2. Protect the route with Backstage authentication and an appropriate permission.
3. Create the `DeploymentApi` interface with a `getStatus(entityRef)` method.
4. Implement `DeploymentApiClient` using the Discovery API and Fetch API.
5. Register the client via an API factory in Classic Frontend System or `ApiBlueprint` in New Frontend System.
6. Create a component calling `useApi(deploymentApiRef)` and rendering loading, error, empty, and success states.
7. Verify Discovery API resolves the right backend URL locally and behind a reverse proxy.
8. Test calling an external API through the proxy with `allowedMethods: ['GET']`.
9. If upstream needs a secret, move the credential to the backend plugin and never expose it to the frontend.
10. Make a backend-to-backend request to Catalog using Discovery Service and a plugin request token.
11. Test HTTP 401, 403, 404, 429, and 5xx.
12. Write frontend tests using `mockApis.discovery` and `mockApis.fetch`.
13. Verify unauthorized users cannot call the route directly.
14. Document the API contract, plugin ID, endpoints, auth flow, and error handling.

Tracking table:

| Item | Result to verify | Notes |
| --- | --- | --- |
| Backend route | Route operates under the right plugin ID | ... |
| Discovery | Base URL resolves per environment | ... |
| Fetch | Requests hit the right path with auth | ... |
| Utility API | Component depends only on domain interface | ... |
| Frontend system | Factory/Blueprint registered properly | ... |
| Proxy | Only required routes and methods allowed | ... |
| Backend auth | Invalid requests rejected | ... |
| Service-to-service | Token targets right plugin and is never reused | ... |
| Error handling | UI handles loading/error/empty/success states | ... |
| Tests | Discovery/Fetch and API client mocked | ... |

## 26. Checklist and Completion Criteria

- [ ] Identified whether the API lives in a backend plugin, another plugin, an external API, or behind a proxy.
- [ ] Frontend uses the Discovery API to resolve base URLs by plugin ID.
- [ ] Calls `getBaseUrl` right before each request; never hard-codes or caches URLs long-term.
- [ ] Frontend uses the Fetch API for Backstage requests requiring auth behavior.
- [ ] API client checks `response.ok`, parses, and validates responses.
- [ ] API interface/`ApiRef` lives in a shareable package if other plugins need it.
- [ ] Classic Frontend uses API factories and refs from the right package.
- [ ] New Frontend System uses `coreApis`, `ApiBlueprint`, and `createFrontendPlugin` per current version.
- [ ] Component retrieves the API via `useApi` and handles loading/error/empty/success.
- [ ] Proxy routes restrict credentials, methods, and headers.
- [ ] Upstream secrets reside solely on the backend/secret manager.
- [ ] Backend routes enforce authentication, authorization, and input validation.
- [ ] Backend-to-backend calls use Discovery Service and plugin request tokens scoped to the target.
- [ ] Service-to-service tokens are minted right before requests, never stored or reused.
- [ ] Requests acting on behalf of a user preserve caller credentials when appropriate.
- [ ] Appropriate timeout, cancellation, pagination, retry, and cache policies are in place.
- [ ] Unit/integration tests mock Discovery, Fetch, and the API client.
- [ ] Tested 401, 403, 404, 429, 5xx, and network failures.
- [ ] No credentials or sensitive data appear in frontend bundles, logs, or error messages.
- [ ] Verified behavior when Backstage runs behind a reverse proxy or split backend.

Learners complete the **Frontend Plugins — Calling Backends via Discovery, Fetch, and Utility APIs** topic when they can target the right backend by plugin ID, use the Fetch API with Backstage auth, encapsulate HTTP clients as Utility APIs, choose between proxy and backend plugins for external services, and authenticate service-to-service calls between backend plugins. This forms the foundation for **DEVOPS_BACKSTAGE** to build frontend plugins that deploy cleanly across environments, remain easy to test, and keep credentials and authorization at the proper boundaries.

## References

- [Backstage — Consuming Utility APIs](https://backstage.io/docs/frontend-system/utility-apis/consuming/)
- [Backstage — Creating Utility APIs](https://backstage.io/docs/frontend-system/utility-apis/creating/)
- [Backstage — Testing with Utility APIs](https://backstage.io/docs/frontend-system/utility-apis/testing/)
- [Backstage — Utility APIs Overview](https://backstage.io/docs/api/utility-apis/)
- [Backstage — DiscoveryApi Reference](https://backstage.io/api/stable/types/_backstage_frontend-plugin-api.index.DiscoveryApi.html)
- [Backstage — FetchApi Reference](https://backstage.io/api/next/types/_backstage_frontend-plugin-api.index.FetchApi.html)
- [Backstage — Using the Backstage Proxy from Within a Plugin](https://backstage.io/docs/tutorials/using-backstage-proxy-within-plugin/)
- [Backstage — Proxying](https://backstage.io/docs/plugins/proxying/)
- [Backstage — Backend Discovery Service](https://backstage.io/docs/backend-system/core-services/discovery/)
- [Backstage — Service-to-Service Authentication](https://backstage.io/docs/next/auth/service-to-service-auth/)
- [Backstage — HTTP Auth Service](https://backstage.io/docs/backend-system/core-services/http-auth/)
