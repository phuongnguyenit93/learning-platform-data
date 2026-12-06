# Organizing Apps, Backends, Plugins, and Shared Packages in a Backstage Monorepo

## 1. The Big Picture

Backstage is a plugin-based platform for building a **developer portal**. In the **DEVOPS_BACKSTAGE** module, the goal is to combine the **Software Catalog**, ownership metadata, **Software Templates**, **TechDocs**, DevOps integrations, and identity management into an extensible and securely deployable self-service portal. To achieve this, you must understand how a Backstage project organizes source code in a monorepo, where the UI, server, plugins, and shared libraries are developed together while maintaining clear dependency boundaries.

A typical Backstage application consists of four component groups:

| Component | Primary role | Typical location |
| --- | --- | --- |
| **Frontend app** | Assembles pages and UI plugins into a React application; configures navigation, theme, and browser-side APIs | `packages/app` |
| **Backend app** | Starts the Backstage server; registers backend plugins, modules, core services, and runtime configuration | `packages/backend` |
| **Plugin** | Packages a capability: Catalog pages, project creation, docs, CI/CD integrations, or internal features | `plugins/<name>`, `plugins/<name>-backend`, ... |
| **Shared package** | Provides reusable types, contracts, utilities, or UI components not tied to a specific app | `plugins/<name>-common`, `plugins/<name>-react`, `packages/<shared-name>`, or other workspace directories |

Key distinction: **monorepo** describes how source code and dependencies are managed; **plugin** describes a functional extension unit; and **app/backend** is where those parts are assembled into runnable artifacts. One repository may contain many packages, yet not every package produces a separate service or container.

```mermaid
flowchart TB
    Dev[Developer] --> UI[Frontend app<br/>packages/app]
    UI --> F[Frontend plugins<br/>Catalog / Scaffolder / TechDocs / internal]
    F -->|Discovery API + Fetch API| API[Backend app<br/>packages/backend]
    API --> B[Backend plugins<br/>Catalog / Scaffolder / TechDocs / internal]
    B --> I[Git, CI/CD, cloud, database,<br/>object storage, and identity systems]
    F -. depends on contract .-> C[Shared packages<br/>types / API contracts / UI utilities]
    B -. depends on contract .-> C
```

At runtime, the browser sends requests to backend endpoints; the backend performs controlled processing, communicates with external systems, and returns results. Shared packages establish a **unified contract** between layers without forcing them to depend directly on each other's implementation code.

## 2. Typical Monorepo Structure

An illustrative structure for an internal portal might look like this. The name `portal` and scope `@internal` are examples only; actual package names depend on the project:

```text
developer-portal/
├── package.json                    # Workspace and root-level scripts
├── yarn.lock                       # Dependency version lockfile
├── app-config.yaml                 # Application configuration
├── app-config.production.yaml      # Environment-specific configuration, if used
├── packages/
│   ├── app/
│   │   ├── package.json
│   │   └── src/
│   │       ├── App.tsx             # Assembles pages, routes, APIs (classic frontend)
│   │       └── ...
│   └── backend/
│       ├── package.json
│       └── src/
│           ├── index.ts           # Assembles backend plugins (new backend system)
│           └── ...
└── plugins/
    ├── portal/                     # React plugin for internal portal pages
    │   ├── package.json
    │   └── src/
    ├── portal-backend/             # Backend plugin providing portal APIs
    │   ├── package.json
    │   └── src/
    ├── portal-common/              # Contracts/types shared by both sides
    │   ├── package.json
    │   └── src/
    ├── portal-react/               # Shared React components/hooks, if needed
    │   └── ...
    └── catalog-backend-module-internal/
        └── ...                    # Module extending Catalog backend, if needed
```

This layout is not rigid: `packages/app` and `packages/backend` are common naming conventions, while the number of plugins, shared packages, and their locations can vary. Official Backstage plugins are normally installed as npm dependencies; **you do not need to copy the source code of every official plugin** into your application repository's `plugins/` folder.

Monorepos commonly use **Yarn workspaces** so multiple packages can depend on each other by the package name declared in `package.json`. Illustrative root configuration:

```json
{
  "private": true,
  "workspaces": {
    "packages": ["packages/*", "plugins/*"]
  }
}
```

In practice, configuration can vary by Yarn version and Backstage template. What matters is that each workspace folder has its own `package.json` with a `name`, appropriate dependencies, and internal export entrypoint. **Workspaces link packages by name**, while the lockfile pins the dependency version graph; simply placing two directories side by side does not grant them permission to import from each other.

## 3. Frontend App: Assembly Point for User Experience

`packages/app` is the browser-side **composition root**. It decides which pages the portal has, which routes display them, and provides runtime APIs such as routing, user identity, or notifications. For example:

- `/catalog` displays software entities and owners.
- `/create` provides Software Templates to scaffold new services.
- `/docs` or the docs tab on an entity page displays TechDocs.
- `/portal` provides an internally developed dashboard.

With the **classic frontend**, the app typically configures `createApp`, `App.tsx`, `FlatRoutes`, `Route`, and extensions or pages exported from plugins. The following snippet illustrates only the **wiring** step; other parts of `App.tsx` such as the API registry, auth providers, and entity routes remain as in the actual template:

```tsx
// packages/app/src/App.tsx (illustrative excerpt, classic frontend)
import { FlatRoutes } from '@backstage/core-app-api';
import { Route } from 'react-router-dom';
import { CatalogIndexPage } from '@backstage/plugin-catalog';
import { ScaffolderPage } from '@backstage/plugin-scaffolder';
import { PortalPage } from '@internal/plugin-portal';

const routes = (
  <FlatRoutes>
    <Route path="/catalog" element={<CatalogIndexPage />} />
    <Route path="/create" element={<ScaffolderPage />} />
    <Route path="/portal" element={<PortalPage />} />
  </FlatRoutes>
);
```

This role differs from a **frontend plugin**: the app selects and wires features, whereas the plugin encapsulates the UI logic of that feature (pages, components, API references, route references). If the `portal` plugin should be reusable in another app, its logic must not depend back on `packages/app`.

In the **new frontend system**, Backstage supports assembly based on frontend extensions and feature discovery rather than only manual route registration in the classic style. When maintaining a repository, inspect the actual codebase to identify which system it uses and follow one consistent model; do not paste classic examples verbatim into a new frontend system configuration.

## 4. Backend App: Assembly Point for Services and Server Plugins

`packages/backend` is the server startup entrypoint, assembling backend plugins and backend modules with Backstage platform services. In the **new backend system**, the common pattern is `createBackend()` and `backend.add(...)`:

```ts
// packages/backend/src/index.ts (new backend system illustration)
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-catalog-backend'));
backend.add(import('@backstage/plugin-scaffolder-backend'));
backend.add(import('@backstage/plugin-techdocs-backend'));
backend.add(import('@internal/plugin-portal-backend'));

backend.start();
```

The `backend.add(...)` calls convey the architectural intent: **the backend app chooses which plugins to run**; each plugin registers its initialization logic and declares required services. In the new system, a backend plugin can request `coreServices.logger`, `coreServices.httpRouter`, `coreServices.database`, `coreServices.config`, and appropriate identity/auth and permission services. The infrastructure supplies those services via dependency injection.

The backend app should not contain all logic for Catalog, CI/CD, TechDocs, or internal business APIs. That logic belongs in the respective backend plugins or backend modules. Putting feature logic directly in the backend entrypoint makes replacing, reusing, and testing individual features harder.

### How Do a Backend Plugin and a Backend Module Differ?

A **backend plugin** is a backend-level capability installed on the server, such as Catalog, Scaffolder, TechDocs, or an internal dashboard API. A **backend module** extends a backend plugin through the extension points exposed by that plugin. For instance, to add an **entity provider** or **processor** to Catalog, a team can write a dedicated Catalog module instead of modifying the official Catalog plugin code.

```text
packages/backend
  ├── @backstage/plugin-catalog-backend       (backend plugin)
  ├── @backstage/plugin-scaffolder-backend    (backend plugin)
  └── @internal/plugin-catalog-backend-module-internal
       └── registers Catalog integration via extension point
```

Important condition: a module may only use extension points published by the plugin, matching compatible versions. Never treat a private internal file inside a plugin as a stable API.

**Note on legacy backend:** some older projects use `packages/backend/src/plugins/*.ts` and a `createRouter`/`createEnv` pattern assembled in `index.ts`. That is the **legacy backend system**. The new backend system moves logic into backend plugins/modules using `createBackendPlugin`, `createBackendModule`, and `backend.add`. During upgrades, consult the corresponding version and migration guide; do not treat the two entrypoint styles as interchangeable for copying code snippets across.

## 5. Plugins and Shared Packages: Separating Responsibilities

A portal feature that has both UI and API should generally be split into packages along **runtime boundaries**, for example:

| Example package | Where does it run? | What should it contain? | What should it NOT contain? |
| --- | --- | --- | --- |
| `@internal/plugin-portal` | Browser | React pages, frontend extensions, hooks, API clients, routes | DB drivers, secrets, or backend authorization logic |
| `@internal/plugin-portal-backend` | Node.js backend | REST routers, business logic, DevOps connections, DB access via services | React UI and app navigation |
| `@internal/plugin-portal-common` | Both sides | Environment-agnostic TypeScript types, DTOs, constants, and contracts | `fs`, database clients, Express, or React DOM |
| `@internal/plugin-portal-react` | Browser | React components/hooks shared across multiple frontend plugins | Server components, secrets, and direct DB connections |
| `@internal/plugin-catalog-backend-module-internal` | Node.js backend | Extension point registration extending Catalog | Forks of the Catalog plugin or app bootstrap |

Sometimes the ecosystem also uses the `-node` suffix for Node.js backend-only contracts or utilities (such as extension point definitions or backend interfaces). Thus `-common` and `-node` are not interchangeable: put in `-common` only what truly works in both browser and server environments.

### Dependency Direction Is an Architectural Rule

```mermaid
flowchart TD
    A[packages/app] --> F[plugin-portal]
    B[packages/backend] --> S[plugin-portal-backend]
    F --> C[plugin-portal-common]
    S --> C
    F --> R[plugin-portal-react]
    R --> C
    S --> N[backend contracts / -node when needed]
```

The arrows indicate **source-code imports/dependencies**, not runtime requests. Avoid the following dependencies:

1. A frontend plugin importing source files or routers directly from a backend plugin.
2. A backend plugin importing from `packages/backend` just to grab config or helpers; this creates a reverse dependency back into app bootstrap.
3. A `-common` package depending on React, Node.js APIs, or server libraries, breaking the browser bundle.
4. Two plugins having circular imports to call each other; replace with shared contracts, APIs, or explicit extension points.
5. `packages/app` turning into a dumping ground for all shared components, forcing plugins to depend back on the app.

Enforce dependency direction from `package.json` and `import` statements. An internal module is only worthwhile if its API boundary, ownership, and versioning are clearly managed.

## 6. End-to-End Example: A Portal Page Displaying Backend Data

Suppose the platform team wants to add a **Service Health** page so developers can view integration health for a service. This feature needs a UI view, a backend API call, and a shared data contract.

**Step 1 — Define the contract in a shared package.** This TypeScript type uses only primitive types and does not reference React or Node.js:

```ts
// plugins/portal-common/src/types.ts
export type ServiceHealth = {
  entityRef: string;
  state: 'healthy' | 'degraded' | 'unknown';
  checkedAt: string; // ISO 8601 timestamp
};
```

The type is exported through the package's public entrypoint, and both frontend and backend declare a dependency on `@internal/plugin-portal-common`. A shared type catches mismatches at compile time; **it does not automatically validate JSON at runtime**. Data from external systems still needs validation at the backend boundary.

**Step 2 — The backend plugin provides the endpoint.** The minimal example below illustrates creating a plugin with an HTTP router in the new backend system. Hardcoded data merely demonstrates the call flow; a real system needs integration services, error handling, and access control checks:

```ts
// plugins/portal-backend/src/plugin.ts
import { Router } from 'express';
import { createBackendPlugin, coreServices } from '@backstage/backend-plugin-api';
import type { ServiceHealth } from '@internal/plugin-portal-common';

export const portalBackendPlugin = createBackendPlugin({
  pluginId: 'portal',
  register(env) {
    env.registerInit({
      deps: { httpRouter: coreServices.httpRouter },
      async init({ httpRouter }) {
        const router = Router();
        router.get('/health', (_req, res) => {
          const result: ServiceHealth = {
            entityRef: 'component:default/payments-api',
            state: 'healthy',
            checkedAt: new Date().toISOString(),
          };
          res.json(result);
        });
        httpRouter.use(router);
      },
    });
  },
});

export default portalBackendPlugin;
```

For `backend.add(import('@internal/plugin-portal-backend'))` to resolve the plugin from the package, the package's public entrypoint must re-export this default export, e.g., `plugins/portal-backend/src/index.ts` containing `export { default } from './plugin';`. Similarly, `portal-common`'s entrypoint must export `ServiceHealth` so other packages can import it by workspace package name.

Once this package is registered by the backend app, the router is mounted under the API path corresponding to the plugin ID; under standard Backstage configuration, the illustrative endpoint is `/api/portal/health`. Avoid hardcoding the backend origin in the frontend because hosts, prefixes, or proxies can change between local and production environments.

**Step 3 — The frontend plugin accesses the backend via Backstage APIs.** For example, a function in the frontend plugin can accept `DiscoveryApi` and `FetchApi` to locate the right address and issue the HTTP call:

```ts
// plugins/portal/src/api/getServiceHealth.ts
import type { DiscoveryApi, FetchApi } from '@backstage/core-plugin-api';
import type { ServiceHealth } from '@internal/plugin-portal-common';

export async function getServiceHealth(
  discoveryApi: DiscoveryApi,
  fetchApi: FetchApi,
): Promise<ServiceHealth> {
  const baseUrl = await discoveryApi.getBaseUrl('portal');
  const response = await fetchApi.fetch(`${baseUrl}/health`);
  if (!response.ok) {
    throw new Error(`Portal API returned HTTP ${response.status}`);
  }
  return (await response.json()) as ServiceHealth;
}
```

Inside a React component, the frontend plugin obtains these APIs via the API reference/hook appropriate for the repository's frontend system, manages loading/error state, and renders the data. `packages/app` only imports and attaches `PortalPage` to a route. In production, validate inputs and responses, enforce permissions in the backend, and keep secrets or secret tokens out of the browser.

**Final flow:** `Browser → PortalPage → DiscoveryApi/FetchApi → /api/portal/health → portal-backend → DevOps integration → response DTO → UI`. The shared contract governs the data shape, while runtime layers keep separate responsibilities.

## 7. Combining Catalog, Software Templates, and TechDocs in One Portal

The monorepo architecture delivers real value when multiple Backstage features collaborate on **the same entity model** while remaining implemented as independent plugins:

| Need | Frontend | Backend | Data / integration point |
| --- | --- | --- | --- |
| Look up services, owners, lifecycle | Catalog UI, entity detail pages | Catalog backend and providers/processors | Entity metadata, `catalog-info.yaml`, discovery sources |
| Scaffold services via templates | Scaffolder UI | Scaffolder backend and actions/modules | Software Templates, Git provider, pipeline bootstrap |
| Read docs alongside entities | TechDocs UI | TechDocs backend | Built/published docs, documentation storage |
| View CI/CD or cloud status | Internal UI plugin | Integration backend plugin/module | CI/CD API, cloud API, observability systems |
| Sign in and access control | Frontend auth integration | Backend identity/auth and permission integration | Identity provider, policies, and per-action permissions |

**Self-service journey example:** a user opens a Software Template, enters a name and owner, and Scaffolder executes the configured actions to create a repository, set up a pipeline, and generate entity metadata. The Catalog picks up the entity from configured sources; the user opens the entity page to view the owner, TechDocs, and deployment status. DevOps integration plugins fetch live data through the backend rather than stuffing arbitrary dynamic status into metadata files.

`catalog-info.yaml` declares metadata for **entities managed by the Catalog**; it can reside in service repositories and be read by the Catalog from registered locations. This file is **different** from `app-config.yaml` at the Backstage root: `app-config.yaml` configures the portal application itself and its integrations. Distinguishing the two prevents confusing Catalog data with system settings.

Ownership management must be designed end-to-end: `spec.owner` metadata links an entity to a Catalog group/user; the identity system maps the signed-in person to a Backstage identity; permission policies decide who can perform sensitive actions. **Owner metadata alone is not sufficient to grant permissions** to provision resources, access secrets, or run privileged actions.

## 8. Designing Boundaries When Scaling the Portal

### When to Add a Plugin, Module, or Shared Package?

| Scenario | Sensible decision | Reason |
| --- | --- | --- |
| Need a dedicated admin page and dedicated endpoints | Frontend plugin + backend plugin; `-common` if contracts are shared | Clearly separates browser and server |
| Only need to add an entity processor/provider to Catalog | Catalog backend module | Extends Catalog via official extension points |
| Multiple plugins share runtime-agnostic DTO types or entity utilities | `-common` package | Avoids duplicating contracts |
| Multiple frontend plugins reuse React tables or hooks | `-react` package | Keeps UI reusable and avoids app dependency |
| A helper used only by backend plugins requiring Node.js APIs | `-node` package or dedicated backend library | Prevents pulling backend code into the browser |
| Only adding a route to an existing UI plugin | Adjust app composition | No need for a new package yet |

Every new package adds API maintenance, testing, and dependency overhead. Split out a package when there is a clear functional/runtime boundary or reuse need; do not create a new package just for one file or one component.

### Config, Secrets, and API Boundaries

Proper source organization alone is not enough for secure operations:

- Application configuration is read through the appropriate Backstage config API/service; environment-specific values are managed via deployment configuration. Secrets and credentials must only be accessed in the backend—never placed in frontend config or JavaScript bundles.
- Git, CI/CD, and cloud integrations run in the backend when privileged tokens are required; the frontend calls authenticated and permission-checked backend endpoints.
- The backend must validate inputs, configure timeouts, handle upstream rate limits/errors, and avoid returning sensitive data. A working endpoint does not mean it is properly policy-protected.
- When calling APIs between backend plugins, prefer service contracts supported by the backend system or properly authenticated HTTP communication; never import private implementations from another plugin.
- Use `DiscoveryApi` and `FetchApi` so the frontend respects Backstage's URL configuration and auth mechanisms; verify CORS, base URLs, and reverse proxies during deployment.

### Versioning and Migration

Backstage documentation or examples may belong to the **classic frontend**, **new frontend system**, **legacy backend**, or **new backend system**. They differ in plugin assembly APIs and integration packages. When extending an active project, identify the current system before adding dependencies and pick compatible Backstage package versions. Avoid mixing two bootstrap styles or combining deprecated APIs without a migration path.

In a monorepo, a change in a shared package can break both frontend and backend. Manage public API exports, type compatibility, HTTP schema changes, Backstage package versions, and transitive dependencies. If a breaking contract change is unavoidable, update all callers in the same PR or provide a clear transition strategy.

## 9. Testing and Deploying Along Architectural Boundaries

A monorepo enables centralized builds and tests, yet testing must still target each runtime:

| Layer | Priority tests | Common bugs caught |
| --- | --- | --- |
| `-common` | Unit tests for pure functions, type/schema contract checks | Wrong DTO fields, incompatible contract changes |
| Frontend plugin | Component tests, mocked APIs, loading/error/permission states | Broken routes, incorrect rendering, missing error handling |
| Backend plugin/module | Router unit/integration tests, service dependencies, auth/permissions, external data | Wrong HTTP status, connection failures, broken permission checks |
| App/backend composition | Smoke tests, route/backend registration checks, environment config checks | Missing dependencies, uninitialized plugins, wrong URLs |
| End-to-end portal | Flow from template → entity → docs → integrations | Plugins work individually but fail to connect across the journey |

Exact execution commands depend on `scripts` in the repository's `package.json`. Run lint, type-check, build, and tests relevant to modified packages; then verify at least one cross-frontend-and-backend journey in a suitable environment. The workspace dependency graph helps scope blast radius, while E2E tests remain necessary for flows combining Catalog, Scaffolder, and TechDocs.

At deployment time, the frontend may be served alongside the backend or hosted separately depending on infrastructure; the backend is where identity, permissions, database, network egress, and secrets are configured. Deployment units depend on operational architecture—**do not infer deployment count directly from package count**. Every environment must consistently configure URLs, TechDocs storage, Catalog providers, and integration endpoints.

## 10. Checklist Before Modifying a Backstage Monorepo

Before creating a package or altering architecture, answer these questions:

1. Does the change belong to app composition, backend bootstrap, a feature plugin, or a shared contract?
2. Does this code run in the browser, the Node.js backend, or both? Are its dependencies compatible with that runtime?
3. Is the package exported via its public entrypoint and declared as a dependency using its workspace package name?
4. Are there any reverse imports from a plugin to the app, circular dependencies, or imports of another plugin's private implementation?
5. Does the backend extension use official extension points and service injection rather than patching third-party plugin code?
6. Does the UI-to-server API properly apply discovery, auth, input validation, permissions, and error handling?
7. Are Catalog entities, owners, Software Templates, and TechDocs connected through appropriate metadata and routes?
8. Which packages/callers are affected by contract changes? Do builds and tests cover them?
9. Is the repository using the classic or new frontend/backend system? Are the new code patterns compatible with the current version?

A sound **DEVOPS_BACKSTAGE** architecture keeps `packages/app` and `packages/backend` lean as **assembly layers**, keeps features in plugins, keeps contracts in runtime-appropriate packages, and extends official plugins via supported extension points. As a result, Software Catalog, Templates, TechDocs, and DevOps integrations can evolve independently while forming a unified, testable, and securely operated developer portal.
