# Request Flow from the Frontend to Backend Plugins and External Systems

> **Scope:** Architecture of **DEVOPS_BACKSTAGE**, a developer portal built with Backstage. This lesson traces a request from the React frontend, through Backstage APIs and a backend plugin, to an external DevOps system and back to the UI. Examples tie into the Software Catalog, ownership metadata, Software Templates, TechDocs, custom plugins, identity, and secure portal deployment.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish between **frontend routes**, **backend plugin endpoints**, and **external system APIs**.
2. Accurately describe the path of an HTTP request, including service discovery, authentication credentials, authorization, business logic, data transformation, and response handling.
3. Design a frontend plugin that calls the right backend plugin using the Discovery API and Fetch API without hardcoding server addresses.
4. Explain when to use a direct request, the Backstage Proxy, or a custom backend plugin.
5. Identify where to verify identity, access permissions, integration secrets, network errors, timeouts, and observability.
6. Analyze why long-running tasks such as creating a repository or running a pipeline require an asynchronous lifecycle.

## 2. Where Does Backstage Fit in the Flow?

Backstage is a **developer portal**: it brings together software discovery, documentation, component creation, and usage of engineering tools. By default, it does not replace Git, CI/CD, Kubernetes, monitoring tools, or identity management systems.

In a typical deployment:

- **Browser:** runs the Backstage frontend app and UI plugins. Users click buttons, open entity pages, read documentation, and inspect pipelines.
- **Frontend plugin:** provides pages, React components, UI routes, and API clients. The frontend should only hold data safe to expose to the browser and use appropriate authentication mechanisms.
- **Backstage backend:** a Node.js application hosting backend plugins and core services. It can run in a single process or be split into multiple deployments.
- **Backend plugin:** provides endpoints and business logic for a functional domain, such as Catalog, Scaffolder, TechDocs, or a custom plugin named `delivery`.
- **Core services:** provide the HTTP router, discovery, auth/httpAuth, configuration, logging, database, cache, scheduler, and utilities injected into plugins.
- **External systems:** GitHub/GitLab, Jenkins, Argo CD, the Kubernetes API, Vault, observability systems, or internal APIs.

A single Backstage screen may call multiple backend plugins, and a single backend plugin may call multiple external systems. Therefore, **there is no single request chain for every plugin**; each action has its own topology and lifecycle.

### 2.1 Logical Diagram

```mermaid
flowchart LR
  U["Developer"] --> B["Browser<br/>Backstage frontend"]
  B --> F["Frontend plugin<br/>React + API client"]
  F --> D["Discovery API<br/>resolve base URL"]
  D --> F
  F -->|"HTTPS + credentials"| G["Ingress / reverse proxy<br/>Backstage backend"]
  G --> H["HTTP router<br/>/api/:pluginId"]
  H --> P["Backend plugin<br/>auth, permissions,<br/>business logic, transformation"]
  P --> C[("Database / Cache<br/>if needed")]
  P --> E["External API<br/>CI/CD, Git, K8s..."]
  E --> P
  P -->|"JSON / error code"| F
  F --> B
```

**Common pitfall:** UI URLs like `/catalog/default/component/payment` belong to the frontend application router. `/api/catalog/entities` is a backend HTTP endpoint. A UI path **does not automatically** map to a backend endpoint of the same name.

### 2.2 Three Route Types and Their Owners

| Type | Example | Who handles it? | Role |
|---|---|---|---|
| Frontend route | `/catalog/default/component/payment` | React router / frontend plugin | Render pages and UI state |
| Backstage endpoint | `/api/delivery/jobs` | `httpRouter` of the `delivery` backend plugin | Validate requests and provide internal APIs |
| External endpoint | `https://ci.example.internal/api/jobs` | Standalone CI server | Retrieve actual job information |

In production, a reverse proxy may serve frontend assets and forward `/api/*` to the backend. `app.baseUrl` and `backend.baseUrl` may be different URLs depending on the deployment layout. Never infer the backend URL by concatenating strings onto the browser's current URL.

## 3. Synchronous Flow: Viewing CI Job Status from the UI

Suppose the **DEVOPS_BACKSTAGE** portal has a `Delivery` page showing CI pipelines linked to components in the Software Catalog. A user opens the page and clicks **Load jobs**. Here we choose a backend plugin named `delivery` as the integration layer.

### 3.1 Sequence Diagram from Request to Response

```mermaid
sequenceDiagram
    autonumber
    actor User as Developer
    participant UI as Frontend plugin (React)
    participant Discovery as Discovery API
    participant Fetch as Fetch API
    participant Router as Backstage HTTP router
    participant Plugin as delivery backend plugin
    participant CI as External CI API

    User->>UI: Open /delivery page
    UI->>Discovery: getBaseUrl("delivery")
    Discovery-->>UI: Base URL of backend plugin
    UI->>Fetch: GET {baseUrl}/jobs
    Fetch->>Router: HTTP request + Backstage credentials
    Router->>Router: Enforce default auth policy
    Router->>Plugin: Forward to route GET /jobs
    Plugin->>Plugin: Verify identity and domain permissions
    Plugin->>CI: GET /api/jobs + backend secret
    CI-->>Plugin: CI result or error
    Plugin->>Plugin: Normalize data / error
    Plugin-->>Fetch: HTTP status + JSON
    Fetch-->>UI: Response
    UI-->>User: Job list, status, or error message
```

Key steps:

1. **Interaction:** the React component receives the load event and delegates to the API client; the frontend tracks `loading`, `success`, and `error` states.
2. **Service discovery:** the API client calls `discoveryApi.getBaseUrl('delivery')` to resolve the backend plugin's endpoint URL. This step determines the address; it does not fetch CI data yet.
3. **Calling the Backstage API:** `fetchApi.fetch(...)` sends the HTTP request to the backend. When properly configured, the Fetch API handles Backstage's credential flow; avoid issuing unauthenticated custom requests to protected endpoints.
4. **Routing:** the reverse proxy routes the request to the backend; core `httpRouter` mounts the plugin's routes under the `/api/delivery` prefix. `GET /jobs` thus becomes `GET /api/delivery/jobs`.
5. **Authentication and authorization:** the framework applies the auth policy; the plugin reads credentials when it needs caller identity and performs domain-level permission checks. Being authenticated does not mean being authorized for every action.
6. **External integration:** the backend retrieves the secret from server-side configuration, calls the CI API, handles timeouts/errors, and normalizes the response into a stable contract for the frontend.
7. **Response and rendering:** the backend returns an HTTP status + JSON, and the component updates state accordingly. If the request is aborted due to navigation, the frontend avoids updating an unmounted component.

> **Two separate credential layers:** the Backstage token authenticates the frontend to the backend; the CI token authenticates the backend to the CI system. Never send the CI token to the browser, and do not blindly forward the Backstage token to external systems.

### 3.2 How Are URLs and Addresses Determined?

Illustrative deployment:

```text
Frontend route:        https://portal.example.com/delivery
Backend plugin route:  https://portal.example.com/api/delivery/jobs
External CI route:     https://ci.example.internal/api/jobs
```

This is only an **example topology**. In other environments, frontend and backend reside on different hosts, such as `portal.example.com` and `backstage-api.example.com`. The Discovery API decouples the frontend from the specific deployment layout.

If a backend plugin is created with `pluginId: 'delivery'` and registers `router.get('/jobs', ...)` on `coreServices.httpRouter`, the framework exposes `/api/delivery/jobs` by default. The plugin must be added to the backend instance and initialized successfully for the route to exist.

## 4. Frontend Calling a Backend Plugin

The minimal example uses the API style familiar from the classic Backstage frontend. In the new frontend system, corresponding utility APIs can also be accessed via `@backstage/frontend-plugin-api`; plugin/extension packaging differs, but discovery and fetch principles remain the same.

```tsx
import {
  discoveryApiRef,
  fetchApiRef,
  useApi,
} from '@backstage/core-plugin-api';

type Job = {
  id: string;
  name: string;
  status: 'queued' | 'running' | 'succeeded' | 'failed';
};

type JobsResponse = { jobs: Job[] };

// Example inside a React component of a frontend plugin
function useDeliveryApis() {
  const discoveryApi = useApi(discoveryApiRef);
  const fetchApi = useApi(fetchApiRef);

  async function loadJobs(signal?: AbortSignal): Promise<Job[]> {
    const baseUrl = await discoveryApi.getBaseUrl('delivery');
    const response = await fetchApi.fetch(`${baseUrl}/jobs`, { signal });

    if (!response.ok) {
      throw new Error(`Backstage API returned HTTP ${response.status}`);
    }

    const body = (await response.json()) as JobsResponse;
    return body.jobs;
  }

  return { loadJobs };
}
```

When using this in a real page:

- Invoke `loadJobs` in a user event or controlled effect, managing `loading/error/data`. You can use `AbortController` to cancel requests on unmount or filter changes.
- Perform response schema validation in the API client for untrusted data; the `as JobsResponse` cast above is for brevity in this lesson and **is not runtime validation**.
- Show user-friendly messages for 401/403/404/502 with an appropriate retry action.
- Fetch only the data needed for display. Avoid exposing secrets or internal CI connection details in browser state or logs.

A frontend plugin may use a specialized client, such as the Catalog API or Scaffolder API, instead of calling `fetch` on each endpoint manually. The same principle applies: the frontend accesses data through the appropriate API client, while the backend handles server-side work.

## 5. Backend Plugin: Routing, Processing, and Calling External Systems

The new backend system uses `createBackendPlugin`, `registerInit`, and dependency injection via `coreServices`. The following example illustrates the structure, not a full production-grade CI integration.

```ts
// plugins/delivery-backend/src/plugin.ts
import { coreServices, createBackendPlugin } from '@backstage/backend-plugin-api';
import Router from 'express-promise-router';

export const deliveryPlugin = createBackendPlugin({
  pluginId: 'delivery',

  register(env) {
    env.registerInit({
      deps: {
        httpRouter: coreServices.httpRouter,
        httpAuth: coreServices.httpAuth,
        config: coreServices.rootConfig,
        logger: coreServices.logger,
      },

      async init({ httpRouter, httpAuth, config, logger }) {
        const router = Router();

        router.get('/jobs', async (req, res) => {
          // Only authenticated users can call this route.
          await httpAuth.credentials(req, { allow: ['user'] });

          // TODO: check permission to view jobs for the entity/team.
          const baseUrl = config.getString('delivery.ci.baseUrl');
          const apiToken = config.getString('delivery.ci.token');
          const url = new URL('/api/jobs', baseUrl);

          try {
            const upstream = await fetch(url, {
              headers: {
                Authorization: `Bearer ${apiToken}`,
                Accept: 'application/json',
              },
              signal: AbortSignal.timeout(8000),
            });

            if (!upstream.ok) {
              logger.warn(`CI API returned ${upstream.status}`);
              res.status(502).json({ error: 'CI_UPSTREAM_ERROR' });
              return;
            }

            // Assumes CI returns { jobs: [...] }.
            // Production: validate schema and normalize status before returning.
            const payload = await upstream.json();
            res.status(200).json(payload);
          } catch (error) {
            logger.error('Unable to fetch CI jobs', error as Error);
            res.status(502).json({ error: 'CI_UNAVAILABLE' });
          }
        });

        // Mount: GET /api/delivery/jobs
        httpRouter.use(router);
      },
    });
  },
});
```

In the backend application, the feature must be registered, for example:

```ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();
backend.add(import('@internal/plugin-delivery-backend'));
// ...other plugins and modules
backend.start();
```

Server-only configuration may look like:

```yaml
delivery:
  ci:
    baseUrl: https://ci.example.internal
    token: ${CI_API_TOKEN}
```

`CI_API_TOKEN` must be provided via the backend runtime's secret mechanism. Do not hardcode real tokens in source control, do not expose `delivery.ci.token` to the frontend, and do not log token values. Actual configuration and secret injection mechanisms depend on the deployment environment.

**Items required to make this example production-ready:**

- Check access permissions by entity, owning group, or permission policy before querying CI; checking `allow: ['user']` only verifies principal type and is insufficient for domain authorization.
- Validate CI data and map it to a fixed DTO (`id`, `name`, `status`) so the frontend does not depend on the upstream schema.
- Classify timeouts, DNS failures, CI 401/403 responses, 429, and 5xx errors; map responses without leaking infrastructure details or credentials.
- Use timeouts, bounded retries (only for safe operations), connection pooling, caching, or concurrency limits based on API characteristics.
- Ensure the plugin works with multiple replicas; shared state should be stored in a suitable DB/cache rather than in-memory variables of a single process.

### 5.1 Default Auth Policy and Permission Checks

In the modern backend system, `httpRouter` requires valid credentials on plugin routes by default; policies for specific routes can be adjusted with `addAuthPolicy`. **Never add configuration allowing unauthenticated access just to test an endpoint with curl.**

When caller identity is needed, `httpAuth.credentials(req, { allow: ['user'] })` verifies the request comes from a user. If Backstage identity details such as entity ref or ownership refs are needed, the plugin can use `coreServices.userInfo` and `userInfo.getUserInfo(credentials)`. Deciding whether a user can view jobs or trigger a deployment requires explicit authorization policies: check on the backend, associate resources with entities/teams, and apply the permission framework where appropriate.

Hiding a button in the frontend only improves UX. Users can still call the API URL directly, so protecting sensitive operations must always occur in the backend.

### 5.2 API Contract Stability

An internal contract should maintain a consistent format:

```http
GET /api/delivery/jobs
Authorization: Bearer <backstage-user-token>
Accept: application/json
```

Success response:

```json
{
  "jobs": [
    { "id": "deploy-104", "name": "deploy-payment", "status": "running" },
    { "id": "test-105", "name": "test-payment", "status": "succeeded" }
  ]
}
```

Plugin error response:

```json
{
  "error": "CI_UNAVAILABLE"
}
```

`<backstage-user-token>` in the example request is merely a placeholder, not a real token. The contract should include types/schemas, error code conventions, pagination for large lists, and an evolution plan when upstream changes.

## 6. Choosing How to Connect to External Systems

Backstage supports several strategies. The choice depends on security, CORS, business logic, and operational requirements.

| Approach | Main flow | Suitable when | Constraints to manage |
|---|---|---|---|
| **Frontend calls external API directly** | Browser → External API | API supports HTTPS and CORS, users have direct access rights, no server secret needed | CORS, user network reachability, token issuance, and external info exposure |
| **Backstage Proxy plugin** | Browser → `/api/proxy/...` → External API | Simple forwarding, standardized access point, config-based header injection | Strict route configuration, access limits, and overly broad proxy risks |
| **Dedicated backend plugin** | Browser → `/api/delivery/...` → business logic → External API | Per-entity authorization, multi-source aggregation, caching, schema transformation, workflows, tracing | Writing, testing, and operating backend logic |

Illustrative proxy configuration:

```yaml
proxy:
  endpoints:
    '/ci':
      target: https://ci.example.internal/api
      credentials: require
```

The frontend can call `discoveryApi.getBaseUrl('proxy')` and then call `${baseUrl}/ci/jobs` via the Fetch API. Verify proxy configuration capabilities for your Backstage version; headers containing secrets and allowed paths must be carefully reviewed.

**Selection rule:** if the goal is simply forwarding GET requests to a sufficiently safe API, the proxy typically reduces code maintenance; if authorization, business rules, or data normalization are required, a dedicated backend plugin provides a more manageable boundary.

## 7. Not Every Business Flow Is an Immediate Request–Response

The three core features of DEVOPS_BACKSTAGE illustrate different variations:

### 7.1 Software Catalog: Querying and Ingesting Data Are Two Separate Flows

When a user opens an entity page, the frontend calls the Catalog API to read entities already stored/indexed in Backstage. Catalog data is typically built from `catalog-info.yaml`, locations, entity providers, processors, and background processing jobs. Thus:

- **Read flow:** Catalog page → Catalog API → catalog backend → existing catalog data → frontend.
- **Sync flow:** Git source/location registration/provider → ingestion/processing → persist catalog state. This does not necessarily happen inside the same request when a user opens a page.
- Attributes like `metadata.name`, `metadata.annotations`, and `spec.owner` are used by the frontend to display listings, links, and ownership; data freshness depends on the update cycle.

This explains why updating YAML in Git might not immediately appear on the Catalog page: check processing schedules and ingestion errors in addition to the frontend GET request.

### 7.2 Software Templates: Submitting Tasks, Tracking, and Receiving Results

A user chooses a template, fills in parameters, and submits the form. The Scaffolder backend creates a **task**; actions may create repositories, push code, open pull requests, or call CI systems. Tasks can outlast a single HTTP request.

```mermaid
sequenceDiagram
    autonumber
    actor Dev as Developer
    participant FE as Template UI
    participant SF as Scaffolder API / backend
    participant Store as Task storage
    participant Git as Git provider / CI
    Dev->>FE: Fill form, Submit
    FE->>SF: POST create task (params, template)
    SF->>Store: Save task and status
    SF-->>FE: taskId
    SF->>Git: Execute actions per workflow
    Git-->>SF: Result / error
    SF->>Store: Update status and logs
    FE->>SF: Track status/logs (poll/stream)
    SF-->>FE: Events / status
    FE-->>Dev: Succeeded or failed + output links
```

A successful submit API call means **the job was accepted**, not that the repository has been created or the pipeline has finished. Action execution permissions, Git secrets, and input validation still belong to the backend/task runtime.

### 7.3 TechDocs: Reading Published Content

TechDocs pages typically read metadata and documentation content that has been built and stored according to TechDocs configuration. The documentation build/publish process (local, CI, or build service) can be decoupled from read requests. Therefore, a broken TechDocs page can originate from storage permissions, unpublished docs, TechDocs configuration, or the backend API rather than the frontend.

## 8. Identity, Permissions, and Secrets Across Trust Boundaries

Read the flow from a boundary perspective:

```text
Boundary A: Browser -> Backstage backend
  Caller: Backstage user/service principal
  Checks: authentication + authorization for resource/action

Boundary B: Backstage backend -> External DevOps system
  Caller: service account / dedicated token / designed delegation mechanism
  Checks: least privilege, scopes, network policy, audit

Boundary C: Plugin -> Plugin inside backend
  Communication: network APIs and appropriate service discovery/auth
  Do not directly share internal state as an arbitrary library
```

Best practices:

1. **Use HTTPS** for real traffic; configure CORS to exact origins when frontend and backend use different hosts.
2. **Isolate secrets** from the frontend bundle. Secret configuration must only be accessible at backend runtime; use a secret manager or environment injection.
3. **Enforce server-side permissions:** for example, a user may view a Component's pipeline without having permission to trigger a production deployment.
4. **Never trust browser input:** validate IDs, queries, payloads, enforce size limits, and prevent arbitrary URLs causing SSRF.
5. **Do not blindly forward credentials:** when calling external APIs, use the token/delegation mechanism appropriate for that API, considering user delegation only when truly needed.
6. **Log selectively:** keep request ID, plugin ID, route, status code, duration, and error category; strip Authorization headers, cookies, access tokens, and sensitive data.
7. **Protect write operations:** consider idempotency keys or deduplication when triggering CI, creating resources, or deploying.

## 9. Errors and End-to-End Flow Observability

A user report that "the page won't load" can fail at any stage. Inspect from inside out following available signals.

| Symptom | Where to check | How to verify |
|---|---|---|
| Blank page / JS chunk error | Frontend build or route config | DevTools Console, Network, artifact version |
| Request sent to wrong host | Discovery / `backend.baseUrl` / ingress | Inspect Request URL, host, path |
| 404 at `/api/delivery/jobs` | Unregistered plugin, wrong `pluginId` or route | Confirm backend startup and plugin routing |
| 401 | Missing/invalid credentials, expired token, auth policy | Safe network headers, backend auth logs |
| 403 | Valid user lacking permissions | Check permission policy, ownership, resource |
| 429 | Backstage or external API rate limit | Check response, limits, and retry policy |
| 502/503/504 | Upstream unavailable, network error, timeout, gateway | Plugin logs, DNS/TLS, health, latency |
| API 200 but wrong UI | Contract mismatch, data mapping, stale cache | Compare JSON with schema, check update timestamp |
| Scaffolder task stuck | Task worker/action, Git/CI, and queue | Task ID, status, task logs, and upstream |

### 9.1 Observing a Specific Request

Layer-by-layer diagnostic pattern:

1. Open **Browser DevTools → Network**, select the specific request, and inspect URL, method, HTTP status, duration, and non-sensitive body.
2. Verify `pluginId` in Discovery and the route path. Distinguish "did not reach backend" from "reached plugin but upstream failed."
3. Search **backend logs** by request/correlation ID and plugin ID. Log upstream wait time, upstream status code, and normalized error category.
4. Check health, DNS, TLS, egress policies, and secret permissions from **where the backend runs**; a connection working on a developer laptop does not prove the backend pod can reach it.
5. For long-running requests, trace across frontend/API/plugin/external API; align timeouts and retries within the overall time budget.
6. For asynchronous tasks, correlate the submit request with `taskId` and per-action logs to pinpoint the real failure.

### 9.2 Resilience

- **Timeouts:** set explicit limits on external APIs to avoid hanging requests indefinitely.
- **Retries:** only auto-retry on transient errors and idempotent operations. Retrying a resource-creating POST can create duplicates.
- **Caching:** use for low-churn read data like aggregated statuses, with appropriate TTL and invalidation; never cache sensitive user-specific results globally.
- **Pagination / batching:** avoid firing hundreds of HTTP requests from an entity table; the backend can aggregate data in batches.
- **Rate limiting:** protect both Backstage APIs and downstream services; consider server load when many users access the portal.
- **Circuit breaking / graceful degradation:** when CI is down, Catalog and TechDocs should remain usable; show a localized error inside the CI widget.

## 10. Designing an Integration Decision by Decision

Suppose you want to add a **View Component pipelines** button to the entity page. Analyze from requirements before coding:

1. **Source data:** which CI-identifying annotation does the entity have? Inputs must be validated; never allow user-supplied arbitrary URLs.
2. **Frontend:** the component only passes a valid entity ref or pipeline ID, calls the API client, and renders status.
3. **Backend:** the plugin owns `GET /jobs?entityRef=...`, verifies the principal, checks view permission for the entity/pipeline, and maps to the CI system.
4. **Upstream:** use a server-side token with read-only scope, apply a timeout, and transform data into the portal's own DTO.
5. **Contract:** define standard statuses; return 404 when the entity/pipeline does not exist, 403 when unauthorized, and a stable upstream error message when CI fails.
6. **Observability:** attach a request ID; use structured logging, measure per-layer latency, track error rates, and avoid logging secrets.

A design is preferable when the UI only knows the portal's `delivery` contract. If switching from Jenkins to another CI system, the backend adapter can change without forcing widespread edits to React components.

## 11. Practice Exercise and Completion Criteria

**Exercise:** Design a `delivery` plugin that displays up to the 20 latest jobs for a Catalog Component and allows viewing job details. No real CI system integration is needed yet; a mock upstream can be used in development.

Tasks:

1. Draw the paths for two requests: loading the job list and viewing a single job's details. Clearly identify who owns each URL.
2. Create a frontend API client using the Discovery API + Fetch API; describe loading, empty, and error states.
3. Create a backend plugin with `pluginId='delivery'`, registering `GET /jobs` and `GET /jobs/:id` via `coreServices.httpRouter`.
4. Propose authorization rules: only members of the Component's owning group can view internal jobs; only authorized roles can trigger deployments.
5. Make the mock upstream return 200, 401, 429, 500, responses slower than timeout, and malformed JSON; record the error codes displayed to the frontend.
6. Describe how to debug a request with a correlation ID from DevTools to backend logs and upstream; explain which secrets must never appear in logs.

**Completion criteria:** able to explain routes, base URLs, auth, and access control; never confuse the Backstage token with the CI token; keep secrets out of the frontend; normalize data and errors; distinguish synchronous GET requests from asynchronous Scaffolder tasks.

### Self-Check Questions

- Why should the frontend call `discoveryApi.getBaseUrl('delivery')` instead of hardcoding `http://localhost:7007/api/delivery`?
- What path do `httpRouter.use(router)` and `router.get('/jobs')` produce when `pluginId='delivery'`?
- If a request passes Backstage authentication, is it automatically authorized to deploy to production? Why?
- Why might a user clicking Submit in Software Templates receive a `taskId` before the repository is created?
- What would you check if a request succeeds on a developer's laptop but times out from the backend running in Kubernetes?
- When is the Backstage Proxy sufficient, and when does a dedicated backend plugin add value?

## 12. References

Official Backstage documentation to cross-reference against the framework version you are deploying:

- [Architecture overview](https://backstage.io/docs/overview/architecture-overview/)
- [Backend Plugins](https://backstage.io/docs/backend-system/architecture/plugins/)
- [Backend Services](https://backstage.io/docs/backend-system/architecture/services/)
- [HTTP Router Service](https://backstage.io/docs/backend-system/core-services/http-router/)
- [HTTP Auth Service](https://backstage.io/docs/backend-system/core-services/http-auth/)
- [Call Existing API](https://backstage.io/docs/plugins/call-existing-api/)
- [Proxying](https://backstage.io/docs/plugins/proxying/)

> **Version note:** the Backstage ecosystem has both a classic frontend system and a new frontend system. Examples use common APIs/patterns to clarify architecture; during implementation, check the packages and guides matching your exact Backstage version.
