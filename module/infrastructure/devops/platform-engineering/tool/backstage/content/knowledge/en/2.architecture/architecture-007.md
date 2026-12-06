# Distinguishing the Current Frontend/Backend Systems from Legacy Architectures in Backstage

## Learning Objectives

After this lesson, you will be able to:

- Explain how Backstage's **frontend** and **backend** carry distinct responsibilities, while each side has both **legacy** and **new system** organizational models.
- Identify which architectural style a Backstage application uses by inspecting its entrypoints, packages, and plugin registration.
- Compare how the **new frontend system** configures UI, pages, APIs, and extensions against assembling React components and routes in the legacy frontend.
- Compare how the **new backend system** handles plugins, modules, services, and dependency injection against manually wiring Express routers and passing environments in the legacy backend.
- Choose a sensible upgrade path when developing a portal combining the **Software Catalog**, ownership metadata, **Software Templates**, **TechDocs**, DevOps plugins, and identity management.

## 1. Why Distinguish the Two Architectural Generations?

Backstage is a platform for building an *internal developer portal*: an application allowing developers to find services, inspect ownership, access documentation, scaffold projects from templates, and reach DevOps tools in a unified experience. In the `DEVOPS_BACKSTAGE` module, we care about both **using built-in capabilities** and **developing and integrating plugins** securely into the portal.

When reading guides, code samples, or a running Backstage repository, you may encounter two ways of organizing the app:

1. **Legacy architecture:** the application explicitly wires many components itself. The frontend declares most routes, layouts, and API providers inside the React app; the backend constructs plugin environments and mounts routers onto Express.
2. **New systems (new frontend system / new backend system):** plugins and modules expose their capabilities through framework extension interfaces. The application assembles them via feature registration, extensions, services, and dependency injection.

These two labels describe **architectural organization and APIs**, not merely "old/new-looking UI" or "older/newer library versions." One application may have already migrated its backend to the new system while still running a legacy frontend, or vice versa during an upgrade phase.

> **Identification rule:** inspect *how the application initializes and registers plugins*. The name of a plugin such as Catalog, Scaffolder, or TechDocs is not enough to determine which architecture it uses.

## 2. Two Independent Axes: Frontend, Backend, and the Boundary Between Them

The **Frontend** is the web application displaying catalog pages, template forms, documentation, navigation, and integration outputs. It is typically a React application accessing APIs over HTTP.

The **Backend** provides endpoints, business logic, and integrations with services such as Git providers, CI/CD systems, databases, catalog sources, or documentation publishers. It also addresses infrastructure concerns like logging, authentication, authorization, configuration, and startup lifecycle.

```mermaid
flowchart TB
    Person[Portal user] --> UI[Backstage Frontend]
    UI -->|HTTP / API| BE[Backstage Backend]
    UI -->|Permission-aware navigation| Links[Links to DevOps tools]
    BE --> CatalogDB[(Metadata sources / database)]
    BE --> Git[Git / SCM]
    BE --> CICD[CI/CD, deployments]
    BE --> Docs[TechDocs / object storage]
    BE --> IAM[Identity and policies]
    BE --> Obs[Observability / monitoring]
```

The diagram shows typical roles; individual integrations may live on the frontend, backend, or a separate service depending on design. **New frontend does not imply new backend**: the two migration tracks have different APIs and impacts.

| Question | Frontend axis | Backend axis |
| --- | --- | --- |
| What does the user see? | Pages, navigation, components, forms, info cards | Data and business outcomes returned to the UI |
| What are the extension mechanisms? | Frontend plugins, frontend modules, extensions, extension blueprints | Backend plugins, backend modules, extension points, services |
| Legacy assembly | Routes, React components, APIs, and layouts configured in the app | Manually creating routers, initializing plugins, attaching Express middleware |
| New assembly | Registering features and extensions for the app to compose | Registering backend features, injecting services, and running the lifecycle |
| Where does security matter? | Sign-in, permission-aware display, UI action controls | Identity verification, API permission checks, and secret protection |

Never use hiding a button in the frontend as the sole authorization control. Dangerous APIs and operations must be protected in the backend or target system.

## 3. Quick Identification in a Backstage Repository

In a self-managed repository following the common layout, starting points are typically `packages/app` and `packages/backend`. This is a common convention, not a mandatory path for every organization.

| Indicator | Legacy frontend | New frontend system |
| --- | --- | --- |
| App initialization | Often uses `createApp` from `@backstage/app-defaults` | Often uses `createApp` from `@backstage/frontend-defaults` |
| Page configuration | `<FlatRoutes>`, `<Route>`, page components wired in app | Pages declared via extensions, e.g., using a Page blueprint |
| API registration | `ApiRegistry` / `apis` and legacy app config | APIs supplied via extension/feature system or matching config mechanism |
| UI plugins | `createPlugin`, `createRoutableExtension` in legacy plugins | `createFrontendPlugin`, `createFrontendModule`, extensions, and blueprints |
| Adding pages | Edit routes/layouts in the app | Add, configure, or replace extensions via features/app config per version support |

| Indicator | Legacy backend | New backend system |
| --- | --- | --- |
| Entry point | Manually creates Express app/router, calls `createRouter(...)` per plugin | `createBackend()`, `backend.add(...)`, `backend.start()` |
| Backend plugin | Init function, plugin environment manually passed by the app | `createBackendPlugin(...)` and `registerInit(...)` |
| Extending plugins | Often edits plugin initialization code or passes options | `createBackendModule(...)`, registered via extension points |
| Dependencies | Passes `PluginEnvironment` or manual parameters | Declares `deps` referencing `coreServices` / service references |
| Characteristic packages | `@backstage/backend-common` in many older projects | `@backstage/backend-defaults`, `@backstage/backend-plugin-api` |

**Inspect application entrypoints first.** A repository can contain both legacy and new APIs simultaneously during migration, through dependencies, or because a plugin uses compatibility adapters. The mere presence of a package in the lockfile **does not prove** the entire application uses that architecture.

You can check for indicators with source search commands:

```bash
# Run at repository root (e.g., when ripgrep is available)
rg -n "createBackend\(|backend\.add\(|createBackendPlugin\(" packages/backend
rg -n "FlatRoutes|createFrontendPlugin|frontend-defaults|createApp\(" packages/app plugins
```

Search matches are only initial signals. Continue by checking **imports**, call sites, and what actually executes at startup.

## 4. Legacy Frontend: The App Manually Wires Most Pages and Navigation

In the legacy frontend, a Backstage application typically defines a React component tree and routes. Catalog, Scaffolder, TechDocs, or custom plugin pages are added to that tree relatively directly.

A **condensed illustrative** example demonstrating route wiring; this is not a complete standalone `App.tsx`:

```tsx
// Legacy frontend style: routes assembled inside the app
import { createApp } from '@backstage/app-defaults';
import { FlatRoutes } from '@backstage/core-app-api';
import { Route } from 'react-router-dom';
import { CatalogIndexPage } from '@backstage/plugin-catalog';
import { ScaffolderPage } from '@backstage/plugin-scaffolder';

const app = createApp();

const routes = (
  <FlatRoutes>
    <Route path="/catalog" element={<CatalogIndexPage />} />
    <Route path="/create" element={<ScaffolderPage />} />
  </FlatRoutes>
);

// In a real app, routes are wrapped in AppRouter/Root/layout
// along with required providers and shell components.
```

In legacy apps, adding a page typically involves:

1. Importing the component or extension exported by the plugin.
2. Adding a `<Route>` where routes are defined.
3. Adding a sidebar item or adjusting layout if needed.
4. Configuring API clients, route bindings, visibility permissions, and related providers.

This style is easy to read when the app is small: you open `App.tsx` and see many routes in one place. However, as a portal grows to many plugins and owning teams, the central app may need edits whenever any plugin adds a page, navigation item, or API. That increases coupling, making independent reuse and upgrades harder.

**Legacy does not mean useless.** A portal running stably on the legacy frontend can still deliver Catalog, Templates, and TechDocs journeys. Reasons to migrate should tie to extensibility, maintainability, plugin compatibility, and a realistic technical roadmap.

## 5. New Frontend System: Plugins Declare Extensions for the App to Compose

The new frontend system shifts focus from "the app manually wires every React route" to "plugins/modules **expose extensions**; the app composes and configures them."

Key concepts:

| Concept | Responsibility |
| --- | --- |
| **Frontend app** | Collects features, initializes the frontend runtime, and creates the root UI |
| **Frontend plugin** | Packaging unit for a group of plugin capabilities, with a plugin ID and extensions |
| **Frontend module** | Adds capabilities, extensions, or config associated with a plugin without editing that plugin directly |
| **Extension** | A node with an identity, output data, and input slots in the UI extension tree |
| **Extension blueprint** | Standardized factory pattern for common extension types like pages, navigation, or APIs |
| **Extension input / data** | Contract specifying what data an extension accepts and outputs for runtime wiring |

Visualizing how a page is assembled:

```mermaid
flowchart TD
    App[Frontend app] --> Features[Frontend plugin / module]
    Features --> Graph[Extension tree]
    Graph --> Pages[Page extensions]
    Graph --> Nav[Navigation extensions]
    Graph --> API[API extensions]
    Pages --> Render[Rendered React UI]
    Nav --> Render
    API --> Render
```

In an app using the new system, the entrypoint often looks like:

```tsx
import { createApp } from '@backstage/frontend-defaults';
import { catalogPlugin } from '@backstage/plugin-catalog/alpha';

const app = createApp({
  features: [catalogPlugin],
});

export default app.createRoot();
```

This is a **minimal API-pattern example** showing how features are wired; exact imports for a specific plugin, automatic feature discovery, and default configuration may differ across Backstage versions. A real portal also needs features for the core app shell, sign-in, navigation, error pages, and other routes per its configuration.

### 5.1. Why Does an Extension Differ from a Regular React Component?

A React component is a UI element that can render. An *extension* also describes **how that element or capability participates in the Backstage app**: its identity, attachment point, provided data, configuration parameters, and connections to other extensions.

For instance, a Catalog details page might need to contribute:

- A page accessible under Catalog's route.
- A navigation item pointing to that page.
- Additional cards or content displayed in supported extension slots.
- A frontend API fetching related info from the backend.

Rather than editing multiple sections of `App.tsx` manually, a plugin or module exposes these capabilities to the runtime. Exact mechanisms depend on the *extension points* and *blueprints* supported by your plugin version.

### 5.2. Plugins, Modules, and Configuration Are Not Synonyms

- A **Frontend plugin** is a feature unit with an identity, typically tied to a domain like Catalog or Search.
- A **Frontend module** adds capabilities to a plugin or app via exposed interfaces; it does not necessarily become a standalone page.
- An **Extension** is a concrete node in the UI extension tree; one plugin can declare many extensions.
- **App configuration** selects, enables/disables, or customizes extension parameters where supported, yet cannot replace every arbitrary code change.

Notable detail: **frontend modules and backend modules are two distinct mechanisms**, even though both use the word "module." You cannot take `createFrontendModule` and use it in place of `createBackendModule`.

### 5.3. When Does the New Frontend Shine?

The new frontend is particularly valuable when multiple teams co-develop plugins for a portal, need clear extension packaging, or want to configure and override parts without editing the central app codebase extensively. However, verify actual support per plugin: some plugins publish new-system entrypoints, while others still rely on legacy APIs or compatibility layers.

Do not assume that because an old React plugin can be imported, it automatically behaves as a full-featured new frontend plugin.

## 6. Legacy Backend: The App Manually Initializes and Mounts Routers

In the legacy backend, the application typically constructs an environment object for each plugin and mounts plugin routers onto an Express API router. Plugin initialization receives a logger, database, config, discovery, token manager, or other pre-built dependencies.

Illustrative pattern using **pseudocode close to legacy structure**:

```ts
// Pseudocode: illustrates how a legacy backend manually wires plugin routers.
const catalogEnv = createEnv('catalog');
const scaffolderEnv = createEnv('scaffolder');

const apiRouter = Router();
apiRouter.use('/catalog', await createCatalogRouter(catalogEnv));
apiRouter.use('/scaffolder', await createScaffolderRouter(scaffolderEnv));

app.use('/api', apiRouter);
```

Function names `createCatalogRouter` and `createScaffolderRouter` above are **illustrative only**, not assertions about specific Backstage package exports. Real projects may use `createRouter` or differently named adapters depending on plugin and version.

This approach grants direct control in the backend entrypoint, at a scaling cost:

- The central app must know how to initialize and connect many plugins.
- It must manually build and pass environments or repeat infrastructure setup.
- Plugin extension hooks often depend on constructor options or editing startup code.
- Startup order and dependency lifecycles easily become tightly coupled to app code.

Legacy backends can still operate reliably. The key difference is **integration and dependency management mechanics**, not that Catalog or TechDocs domain APIs suddenly mean something completely different.

## 7. New Backend System: Backend Features, Services, and Dependency Injection

The new backend system delegates plugin assembly to framework interfaces. The entrypoint is usually shorter and declares which backend features to run:

```ts
// New backend system initialization skeleton
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-catalog-backend'));
backend.add(import('@backstage/plugin-scaffolder-backend'));
backend.add(import('@backstage/plugin-techdocs-backend'));

backend.start();
```

This snippet illustrates **how backend features are registered**. In a real application, you must satisfy dependency requirements, configuration, infrastructure services, plugin integrations, and runtime prerequisites for your version set. Adding a package does not automatically finish configuring Git integrations, storage, TechDocs, or access permissions.

### 7.1. A Backend Plugin Is a Framework-Initialized Feature Unit

New plugins normally declare an identifier and initialization step via `createBackendPlugin`. Required framework services are listed in `deps`.

```ts
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';

export const examplePlugin = createBackendPlugin({
  pluginId: 'example',
  register(reg) {
    reg.registerInit({
      deps: {
        logger: coreServices.logger,
        httpRouter: coreServices.httpRouter,
      },
      async init({ logger, httpRouter }) {
        httpRouter.use('/health', (_req, res) => {
          res.json({ status: 'ok' });
        });
        logger.info('Example plugin initialized');
      },
    });
  },
});
```

Meaning of this example:

1. `pluginId: 'example'` defines the plugin scope.
2. `registerInit` declares the initialization callback for the runtime to execute.
3. `deps` requests `logger` and `httpRouter` via framework-provided service references.
4. `init` runs once matching dependencies are ready; the plugin registers endpoints on its scoped router.

This example focuses on the new API shape and **is not a production-complete health endpoint**. A real endpoint requires access policies, error handling, observability, tests, and a proper health-check strategy. Also, do not confuse this illustrative endpoint with the entire backend's health check mechanism.

### 7.2. Backend Services Solve Shared Infrastructure Needs

Instead of each plugin instantiating its own logger or database connection, the framework supplies **services** and mechanisms to swap implementations when needed.

Typical roles:

| Service / service group | Responsibility |
| --- | --- |
| `coreServices.logger` | Context-aware logging for operations and troubleshooting |
| `coreServices.config` | Accessing managed application configuration |
| `coreServices.database` | Accessing databases according to framework scope and rules |
| `coreServices.httpRouter` | Registering HTTP routes for the plugin |
| `Discovery` | Resolving endpoint addresses of other plugins/services |
| Authentication / authorization integration | Authenticating callers, controlling actions, integrating with policies and identity |
| Scheduler / cache / lifecycle | Scheduled tasks, caching, and lifecycle management |

Exact service reference names and contracts can evolve across Backstage versions. Remember that a plugin **declares dependencies on service contracts**, while the backend runtime determines implementations and supplies matching dependencies. Injecting a service never automatically grants administrative privileges to a plugin.

### 7.3. Backend Modules Add Capabilities to Backend Plugins

A backend plugin can publish **extension points** so other modules can register data sources, processors, actions, endpoints, or integration logic. A backend module uses `createBackendModule` and declares **`pluginId` of the plugin it extends** along with its own `moduleId`.

Example: a team wants to add an entity source to the Software Catalog. Instead of forking the Catalog backend, the team develops a module registering an **entity provider** through Catalog's extension point where supported by the interface and version.

```mermaid
flowchart LR
    Entry[backend.add(...)] --> Catalog[Catalog backend plugin]
    Entry --> Module[Custom Catalog backend module]
    Module --> EP[Catalog extension point]
    EP --> Catalog
    Module --> Provider[Entity provider]
    Provider --> Source[Service metadata source]
```

The diagram shows the conceptual relationship. Modules must use the exact extension points published by the plugin package; not every module has permission to alter every internal component of another plugin.

### 7.4. How Do Plugins, Modules, Services, and Extension Points Differ?

| Concept | Question answered | Example |
| --- | --- | --- |
| **Backend plugin** | Which standalone backend capability runs? | Catalog backend, Scaffolder backend, TechDocs backend |
| **Backend module** | Which integration extends a plugin? | Module adding an entity source or action |
| **Backend service** | Which infrastructure capabilities does the plugin need to run? | Logger, config, database, HTTP router |
| **Extension point** | What does a plugin allow modules to contribute? | Registering an entity source or processor where supported |
| **Backend feature** | Which unit is registered with the backend runtime? | A plugin/module or feature set accepted by `backend.add` |

Key distinction: **a service is a framework-supplied dependency**, whereas **an extension point is a contract a plugin opens for modules to contribute to**. They serve two different purposes.

## 8. Side-by-Side Comparison of the Complete Assembly Models

```mermaid
flowchart TB
    subgraph Legacy["Legacy architecture"]
      LA[App.tsx] --> LR[React routes and layout]
      LA --> LAPI[API/provider setup]
      LB[Backend entrypoint] --> LEnv[Plugin environments]
      LEnv --> LRouter[Plugin routers]
    end
    subgraph New["New systems"]
      NA[Frontend createApp] --> NF[Frontend features]
      NF --> NE[Extensions / blueprints]
      NB[Backend createBackend] --> BF[Backend plugins / modules]
      BF --> DI[Service injection]
      BF --> XP[Extension points]
    end
```

| Aspect | Legacy style | New systems | Practical impact |
| --- | --- | --- | --- |
| Frontend integration | App wires routes and components manually | Plugins/modules expose extensions | Reduces central app edits where extensibility is supported |
| Backend registration | App instantiates routers manually | `backend.add` with backend features | Entrypoint focuses on selecting features |
| Backend dependencies | Passed via env/parameters | Declared via service references | Easier to swap and test dependencies with explicit contracts |
| Extending Catalog | Often edits init code or passes options | Module using matching extension point | Cleaner, more stable integration boundary where APIs support it |
| Portal configuration | Much configuration lives directly in app code | Many choices modeled via features/extensions and config | Customizable via plugin-exposed mechanisms |
| Operational responsibility | Mostly handled by the team assembling the app | Still requires an operating team, now with feature/service contracts | Does not eliminate maintenance, security, or testing needs |

Do not assume every legacy feature has a 1-to-1 new counterpart with the same name and behavior. Many APIs were redesigned, and plugins/dependencies release independently. **Read the migration guide for your exact library versions** before converting a component or router.

## 9. Applying This to Catalog, Templates, TechDocs, and DevOps Plugins

Changing architecture changes how features are **assembled and extended**, while user goals remain a reliable self-service experience.

### 9.1. Software Catalog and Ownership Metadata

Functionally, users still need Catalog pages, searching entities by name, inspecting `spec.owner`, and tracing relations to Systems, APIs, and Resources. The difference lies in where registration and extension happen:

- **Legacy frontend:** add Catalog pages to React routes, attach tabs/cards using legacy APIs and extension mechanisms.
- **New frontend:** include Catalog frontend features in the app; pages, navigation, and content can be configured via extensions if the version supports it.
- **Legacy backend:** initialize the Catalog router and register sources/processors in backend logic using legacy APIs.
- **New backend:** register the Catalog backend plugin; use modules and appropriate extension points to add entity providers, processors, or metadata sources.

`spec.owner` is **ownership relation metadata**, not proof that a user has permission to read or modify a service. User/Group management and authorization rules must be addressed in both architectural generations.

### 9.2. Software Templates and Scaffolder

The project creation experience still involves choosing a template, entering parameters, executing scaffolding steps, and viewing results. Related components can span frontend and backend:

- Scaffolder UI guides users through the project creation form.
- Backend executes actions and workflows per configuration, enforcing preconditions and action permissions.
- In the new backend, extensions such as custom actions can be supplied via backend modules and appropriate extension points.

When upgrading, verify not only whether the form still renders, but also that **custom actions, schemas, execution permissions, SCM integrations, and secret handling** continue working properly.

### 9.3. TechDocs

TechDocs has a frontend for reading documentation and a backend/pipeline for building and distributing content. When migrating architectures, review:

- How TechDocs pages and entity links are wired into the frontend.
- How the TechDocs backend is registered.
- Existing documentation build, storage, and distribution pipelines.
- Access permissions for documentation content, especially internal docs containing sensitive info.

Changing plugin registration style does not automatically migrate generator, publisher, or storage configuration.

### 9.4. Internally Built DevOps Plugins

Suppose the platform team builds a "Deployment Status" page combining CI/CD info:

1. The frontend needs an extension/page displaying status and navigating to relevant tools.
2. The backend needs a secure API path handling CI/CD credentials, errors, timeouts, and access controls.
3. In the new systems, the UI can be packaged as a frontend plugin/module; the backend API can be a backend plugin with core services.
4. When supporting a legacy plugin, verify compatibility mechanisms before trying to drop components or routers into the new runtime.

Never put CI/CD tokens in the browser bundle. Moving to the new architecture does not automatically solve authentication, authorization, or safe calls to target systems.

## 10. Architectural Combinations Encountered During Upgrades

Because frontend and backend communicate across an API boundary, **each side can be evaluated and migrated separately**. Nevertheless, every combination must still verify protocol compatibility, plugin support, authentication, and version constraints.

| Frontend | Backend | Interpretation |
| --- | --- | --- |
| Legacy | Legacy | App wires React routes and backend routers using legacy patterns |
| Legacy | New | Backend uses `createBackend`, while UI still follows legacy patterns |
| New | Legacy | UI uses new features/extensions while backend API remains on legacy model; verify compatibility |
| New | New | Both sides use new systems, though legacy pieces may still run via supported adapters |

**There is no automatic compatibility guarantee** simply because both sides carry the "Backstage" label. A frontend plugin expects a specific API contract, the backend must fulfill that contract, and sign-in/authorization must work end-to-end.

### 10.1. Distinguishing Code Changes from Protocol Changes

- Changing page registration on the frontend mainly affects routes, navigation, and component placement.
- Changing backend plugin registration mainly affects entrypoints, dependencies, modules, and lifecycles.
- If endpoint paths or authentication schemes change, evaluate the **HTTP contract** between both sides.
- If only internal assembly mechanisms change while preserving compatible APIs, user journeys see fewer disruptions.

### 10.2. Legacy Compatibility Must Be Verified

Backstage provides compatibility mechanisms and utilities for certain migration stages. However, not every legacy plugin, API provider, component, or router can be wrapped while retaining every feature. Base each decision on the exact packages and versions in use, matching migration docs, and real functional testing.

## 11. Controlled Migration Roadmap

A working portal with Catalog, Templates, TechDocs, and custom DevOps plugins should migrate based on value and risk rather than rewriting everything at once.

### Step 1 — Inventory the Current Structure

Catalog how both apps initialize, Backstage versions, installed plugins, and internally authored plugins. Identify:

- Frontend and backend entrypoint files.
- Custom frontend routes, extensions, APIs, sidebars, and route bindings.
- Backend routers, services, integrations, schedulers, and extension points.
- Components relying on plugin internals or deprecated packages.

**Desired output:** a mapping table of "current component → corresponding new API/form → support level → verification points."

### Step 2 — Identify Contracts and Critical Journeys

Select key business tasks as test benchmarks:

1. Find a `Component` in the Catalog and identify the right owner.
2. Open an entity, TechDocs, and repository links.
3. Scaffold a new service from a template, verifying the generated repository and metadata.
4. Sign in with organizational identity and verify API and action permissions.
5. Open a DevOps plugin, view status, and verify handling of external system errors or timeouts.

The goal is ensuring users can continue completing their work after migration.

### Step 3 — Choose Which Side to Migrate and Scope the Work

Pick a direction based on real pain points. For example, if the backend entrypoint is hard to maintain due to wiring many routers and configs, evaluate moving to `createBackend` first. If the primary pain is needing heavy `App.tsx` edits to add UI plugins, evaluate the new frontend system and readiness of relevant plugins.

**Never assume both frontend and backend must migrate in a single commit.** Each migration branch must include compatibility tests and a prepared rollback plan.

### Step 4 — Migrate Plugins and Integrations by Contract

For the backend:

- Replace manual router wiring with supported backend features.
- Inspect `coreServices`, configuration, lifecycle, and injected dependencies.
- Move extensions to backend modules/extension points where appropriate.
- Preserve authentication, authorization, auditing, and secret management policies; review any changes in defaults.

For the frontend:

- Add plugins with new entrypoints into the feature set per your version's mechanism.
- Reconfigure routes, navigation, APIs, and customizations using matching extensions/blueprints.
- Clearly isolate components that only offer legacy APIs; use supported adapters or rewrite where needed.
- Verify deep links, visibility permissions, loading/error states, and navigation.

### Step 5 — Test and Roll Out in Stages

| Verification area | What to observe |
| --- | --- |
| Startup | Plugins/services initialize cleanly without missing dependencies or extension errors |
| Functionality | Catalog, Templates, TechDocs, and custom plugins complete core tasks |
| API contract | Endpoints, payloads, and access controls remain compatible with active clients |
| Identity and security | Sign-in, token/identity checks, action permissions, secrets, and logs are sound |
| Operations | Health, logs, tracing, metrics, background jobs, and infra error handling do not regress |
| Experience | Routes, navigation, deep links, error pages, empty states, and performance are acceptable |

Success metrics should track user journeys—such as time to find an owner, service creation success rate, or time to reach a runbook. The count of "upgraded" plugins measures technical progress only, not portal value.

## 12. Common Reasoning Errors

| Misleading assumption | Proper verification check |
| --- | --- |
| "It has `createApp`, so it's the new frontend." | Check package imports: `@backstage/app-defaults` vs. `@backstage/frontend-defaults` indicate two different initialization systems. |
| "It has `@backstage/plugin-catalog-backend`, so it's the new backend." | Inspect whether the plugin is loaded via `createBackend`/`backend.add` or legacy router creation. |
| "Frontend and backend must be on the same generation." | Assess each side and protocol compatibility independently; do not guess from branch names or UI appearance. |
| "A frontend extension is the same as a backend extension point." | Frontend extensions organize UI/features; backend extension points let modules contribute to backend plugins. |
| "A backend service and a backend module are the same." | Services provide infrastructure dependencies; modules extend plugin capabilities. |
| "New frontend just means swapping `<Route>` for another package name." | You must understand the extension tree, feature registration, routes/navigation, and corresponding config. |
| "Using the new backend makes access control automatically secure." | Authn/authz policies, credentials, and endpoints must still be audited independently. |
| "Switching to the new API finishes the migration." | Verify real Catalog data, template actions, TechDocs publishing, and live integration plugins. |

## 13. Identification and Migration Design Exercises

### Exercise A — Identifying Architecture from Entrypoints

Consider two pseudocode snippets:

**Application A**

```ts
// backend/index.ts - illustrative excerpt
const catalogEnv = createEnv('catalog');
apiRouter.use('/catalog', await createCatalogRouter(catalogEnv));
app.use('/api', apiRouter);
```

**Application B**

```ts
// backend/index.ts - illustrative excerpt
const backend = createBackend();
backend.add(import('@backstage/plugin-catalog-backend'));
backend.start();
```

Tasks:

1. Identify which application uses the legacy backend pattern and which shows the new backend system.
2. For Application A, list the responsibilities the entrypoint handles directly.
3. For Application B, identify what the framework resolves when initializing the plugin.
4. Do you have enough information to determine which generation the frontend of each app uses? Why?

**Self-check hint:** A follows the legacy pattern and B follows the new system. B relies on feature/service/lifecycle mechanisms. Inspecting backend code alone cannot tell you the frontend architecture.

### Exercise B — Planning for the `DEVOPS_BACKSTAGE` Portal

Suppose a portal has:

- A Catalog page with ownership metadata for 40 services.
- Scaffolder with two templates creating backend services and libraries.
- TechDocs containing operational runbooks.
- A custom plugin showing pipeline status.
- Sign-in integrated with organizational identity.

You find the frontend wires routes in `App.tsx` and the backend manually initializes plugin routers. Create a migration table with columns: **component**, **current architecture**, **migration direction**, **dependencies to check**, **acceptance tests**. Prioritize the three components with the greatest impact on user experience.

For each track, identify risks around owners, access permissions, template actions, and documentation links. A sound design keeps self-service journeys working smoothly while plugin organization evolves.

## 14. Key Takeaways

The two Backstage architectural generations differ primarily in **how features are packaged, initialized, wired, and extended**. Legacy frontends wire many routes and components in the app; the new frontend system organizes them through frontend features and extensions. Legacy backends manually build environments and routers; the new backend system assembles backend plugins/modules through the runtime, service references, and dependency injection.

When building a portal with **Software Catalog, ownership metadata, Software Templates, TechDocs, and DevOps integration plugins**, identify the generation of **each side** before applying guides or writing code. Always separate architectural APIs from business requirements, verify frontend/backend contracts, and maintain identity management, authorization, and secure operations throughout upgrades.
