# Distinguishing Frontend Plugins, Backend Plugins, Modules, and Core Services in Backstage

## 1. Why Distinguish These Four Components?

Backstage is a platform for building a **developer portal**: where developers discover systems through the Software Catalog, inspect service ownership metadata, use Software Templates for self-service, read TechDocs, and access DevOps tools. Within the **DEVOPS_BACKSTAGE** scope, a new feature typically spans the UI, APIs, and integration infrastructure. Without clear boundaries of responsibility, teams easily put business logic in the frontend, create an entire new plugin just to add a Catalog processor, or turn a core service into a place for product logic.

Backstage distinguishes four primary components:

- **Frontend plugin**: packages features running in the browser and UI extensions.
- **Backend plugin**: owns a server-side capability, including business logic, APIs, state, and integrations.
- **Backend module**: adds or customizes behavior for **an existing backend plugin** through that plugin's extension points.
- **Core service**: provides shared infrastructure to backend plugins and modules—such as configuration, logging, database, or HTTP router—via dependency injection.

**Learning objective:** After this lesson, learners can identify the right component for a requirement, describe the request flow, and write skeleton code illustrating each concept.

## 2. Architecture Map

~~~mermaid
flowchart LR
  Dev["Developer"] --> App["Frontend app"]
  subgraph Browser["Browser"]
    App --> FE["Frontend plugin<br/>pages, cards, navigation"]
  end
  FE -->|"HTTP API + identity"| BP
  subgraph Server["Backend instance (deployment unit)"]
    BP["Backend plugin<br/>API + business logic"]
    Mod["Backend module<br/>adds functionality"]
    EP["Extension point<br/>exposed by plugin"]
    Svc["Core services<br/>logger, config, database, router..."]
    Mod -->|"registers via"| EP
    EP --> BP
    BP -->|"requested via ServiceRef"| Svc
    Mod -->|"requested via ServiceRef"| Svc
  end
  BP --> External["Git, Kubernetes, CI/CD,<br/>database, or other APIs"]
~~~

The **App** is the assembly point for frontend features; the **backend instance** is the assembly point for backend plugins, modules, and service factories. A backend instance can host multiple plugins; you can deploy one or multiple backend instances depending on isolation and scaling needs. Backend plugins retain independent logical boundaries even when co-located in the same process.

An illustrative interaction: a user opens the service health check page on the portal; the frontend plugin renders the page and calls an API; the backend plugin queries health status under the caller's permissions; a backend module (if needed) adds a data collection mechanism; and core services supply the logger, config, database, and related platform utilities.

## 3. Quick Comparison Table

| Criterion | Frontend plugin | Backend plugin | Backend module | Core service |
| --- | --- | --- | --- | --- |
| Where it runs | Frontend app, in the browser | Backend instance | Same backend instance as the extended plugin | Inside backend instance, provided to plugins/modules |
| Primary role | Presentation, interaction, navigation, frontend APIs | Provide server capabilities and domain APIs | Extend/customize an existing backend plugin | Provide shared infrastructure and technical utilities |
| Common declaration | **createFrontendPlugin** | **createBackendPlugin** | **createBackendModule** | **coreServices.xxx** and service factories |
| Connection unit | Frontend extensions, routes, utility APIs | HTTP, services, extension points | Target plugin's extension points and services | ServiceRef resolved by backend to an implementation |
| Examples | Catalog pages, ownership card, TechDocs UI | Catalog backend, Scaffolder backend, service health API | New Catalog processor, new Scaffolder action | Logger, config, database, discovery, httpRouter |
| Domain-independent? | Can own its own experience | Yes, defines a server functional boundary | No: depends on target plugin | No: infrastructure supporting many features |

A **frontend plugin does not necessarily require its own backend plugin**: it can consume existing APIs. A **backend plugin does not necessarily require its own frontend plugin**: it can simply expose APIs for other systems. **Module** in this table refers to a Backstage *backend module*, distinct from standard JavaScript/TypeScript ES modules.

## 4. Frontend Plugin: The Portal User Experience

Frontend plugins organize what users see and interact with: admin pages, dashboards, navigation, cards on Software Catalog entity pages, route bindings, and frontend utility APIs. In Backstage's modern frontend system, plugins are defined with **createFrontendPlugin** from **@backstage/frontend-plugin-api**; features are exposed as **extensions**, often created via blueprints such as **PageBlueprint**.

Example building a service health page. Assume the project already has a **ServiceHealthPage** component:

~~~tsx
// plugins/service-health/src/routes.ts
import { createRouteRef } from '@backstage/frontend-plugin-api';

export const rootRouteRef = createRouteRef();
~~~

~~~tsx
// plugins/service-health/src/plugin.tsx
import {
  createFrontendPlugin,
  PageBlueprint,
} from '@backstage/frontend-plugin-api';
import { rootRouteRef } from './routes';

const healthPage = PageBlueprint.make({
  params: {
    routeRef: rootRouteRef,
    path: '/service-health',
    title: 'Service Health',
    loader: () =>
      import('./ServiceHealthPage').then(m => <m.ServiceHealthPage />),
  },
});

export const serviceHealthPlugin = createFrontendPlugin({
  pluginId: 'service-health',
  extensions: [healthPage],
  routes: { root: rootRouteRef },
  info: {
    packageJson: () => import('../package.json'),
  },
});
~~~

~~~ts
// plugins/service-health/src/index.ts
export { serviceHealthPlugin as default } from './plugin';
~~~

**Explanation:** **PageBlueprint** declares a page extension at the default path **/service-health**; **routes** let other plugins reference the page without hardcoding URLs; **loader** loads the component on demand. Adding the plugin to the frontend app integrates the feature via the frontend system's assembly mechanism. The example assumes the component and package configuration already exist.

The frontend should focus on presentation data, UI state, search/filter experiences, and calling protected APIs. Accessing internal systems with server credentials, writing to databases, or executing DevOps tasks must stay on the backend.

**Version note:** Older Backstage documentation/codebases may use **createPlugin** from **@backstage/core-plugin-api** and legacy route declarations. **createFrontendPlugin** belongs to the new frontend system. When reading an existing codebase, identify which frontend system the app uses before applying examples.

## 5. Backend Plugin: Owner of a Server-Side Capability

A backend plugin owns a relatively independent functional domain—such as Catalog managing entities, Scaffolder handling project creation tasks, or an internal plugin exposing a CI/CD status aggregation API. A backend plugin typically contains HTTP routes, business logic, external integrations, and its own data. Plugins communicate with other plugins over network interfaces rather than calling another plugin's internal implementations directly.

In the backend system, plugins are created with **createBackendPlugin** from **@backstage/backend-plugin-api**. The backend initializes the plugin, resolves service dependencies, and invokes **init**:

~~~ts
// plugins/service-health-backend/src/plugin.ts
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';
import { Router } from 'express';

export const serviceHealthBackendPlugin = createBackendPlugin({
  pluginId: 'service-health',
  register(env) {
    env.registerInit({
      deps: {
        httpRouter: coreServices.httpRouter,
        logger: coreServices.logger,
      },
      async init({ httpRouter, logger }) {
        const router = Router();
        router.get('/summary', (_request, response) => {
          // Sample data; real implementations should call a domain service.
          response.json({ service: 'payments', state: 'healthy' });
        });
        httpRouter.use(router);
        logger.info('service-health backend initialized');
      },
    });
  },
});
~~~

This example registers a **GET /summary** route on the plugin's router. Under the backend's default HTTP mounting, plugin endpoints typically live under **/api/service-health/summary**; environment-specific router/proxy config may alter the actual path. The returned payload here is static to highlight responsibility boundaries; real applications must enforce authentication, authorization, and connect to real data sources.

The backend app wires the plugin using the package's export, for example:

~~~ts
// packages/backend/src/index.ts — excerpt
backend.add(import('@internal/plugin-service-health-backend'));
~~~

In real code, the package name must match the package declared in the workspace. When adding a brand-new capability with its own APIs, lifecycle, and resources, a backend plugin is usually the right choice. When merely adding a processor to the existing Catalog plugin, consider a backend module instead.

## 6. Backend Module: Extending an Existing Plugin

A backend module is a *contract-based* customization point for a plugin. A module declares the **pluginId** of its target plugin and its own **moduleId**; it uses an **extension point** published by the target plugin. Typical examples include adding an **entity processor/provider** to Catalog or adding a **custom action** to Scaffolder.

Key conditions:

1. A backend module extends only **one backend plugin**; it must be installed in the **same backend instance** as the target plugin.
2. Modules interact with the plugin via **extension points**, never by importing private implementations to mutate plugin state directly.
3. A plugin's modules complete **init before the plugin itself** so the plugin receives all extensions during initialization; do not use extension points to register additions after **init** completes.
4. Modules share the service scope of the target plugin; there is no separate module-only service instance tier.

Example module attaching an ownership metadata processor to the Software Catalog. Assume **TeamOwnershipProcessor** implements the appropriate **CatalogProcessor** interface:

~~~ts
// plugins/catalog-backend-module-team-ownership/src/module.ts
import { createBackendModule } from '@backstage/backend-plugin-api';
import { catalogProcessingExtensionPoint } from '@backstage/plugin-catalog-node';
import { TeamOwnershipProcessor } from './TeamOwnershipProcessor';

export const teamOwnershipModule = createBackendModule({
  pluginId: 'catalog',
  moduleId: 'team-ownership',
  register(env) {
    env.registerInit({
      deps: {
        catalog: catalogProcessingExtensionPoint,
      },
      async init({ catalog }) {
        catalog.addProcessor(new TeamOwnershipProcessor());
      },
    });
  },
});
~~~

~~~ts
// packages/backend/src/index.ts — excerpt
backend.add(import('@backstage/plugin-catalog-backend'));
backend.add(
  import('@internal/plugin-catalog-backend-module-team-ownership'),
);
~~~

**Significance:** The Catalog backend still owns the entity ingestion and processing pipeline; the module simply registers a processor through the **catalogProcessingExtensionPoint** interface exposed by Catalog. There is no need to clone Catalog into a separate plugin just to add a processor. The processor itself must be implemented, tested, and configured for real data; the snippet shows how the module plugs into the architecture.

### How Does an Extension Point Differ from a Core Service?

Both mechanisms are referenced in **deps**, yet serve different purposes:

| Concept | Who provides it? | Who uses it? | Example |
| --- | --- | --- | --- |
| **Extension point** | A plugin/module allowing extensibility | Modules extending that specific plugin | **catalogProcessingExtensionPoint** to add a Catalog processor |
| **Core service** | Backend system via service factories | Many backend plugins and modules | **coreServices.logger**, **coreServices.database** |

An extension point represents a *slot for contributing behavior* to a plugin; a core service represents an *infrastructure capability* supplied via dependency injection. Also distinguish **backend extension points** from **frontend extensions**: frontend extensions mount pages/cards/navigation into the UI tree, whereas backend extension points let modules register capabilities into a server plugin.

## 7. Core Service: Shared Platform Provided by the Backend

The backend provides a default set of **core services**, referenced via the **coreServices** object. Plugins and modules declare dependencies in **deps**; the backend resolves the matching service factory and passes the implementation into **init**. Consequently, plugin logic relies on interfaces instead of instantiating loggers, opening database connections, or building plugin discovery mechanisms manually.

Commonly used services:

| ServiceRef | Typical responsibility |
| --- | --- |
| **coreServices.logger** | Plugin-scoped logging |
| **coreServices.config** | Reading application configuration |
| **coreServices.database** | Plugin-scoped database access |
| **coreServices.httpRouter** | Registering the plugin's HTTP handlers/routes |
| **coreServices.discovery** | Resolving endpoint URLs of backend plugins |
| **coreServices.scheduler** | Scheduling periodic tasks |
| **coreServices.auth**, **coreServices.httpAuth** | Handling identity/authorization in backend communication per current APIs |

Example combining configuration and logging:

~~~ts
import { coreServices, createBackendPlugin } from '@backstage/backend-plugin-api';

export const examplePlugin = createBackendPlugin({
  pluginId: 'example',
  register(env) {
    env.registerInit({
      deps: {
        config: coreServices.config,
        logger: coreServices.logger,
      },
      async init({ config, logger }) {
        const environment = config.getOptionalString('example.environment') ?? 'dev';
        logger.info('Starting example plugin', { environment });
      },
    });
  },
});
~~~

The example **does not instantiate** the logger or config service itself. The backend injects implementations; the app can swap service implementations via service factories if needed. Providing a custom service requires defining a **ServiceRef** and registering a factory; adding a service alone does not automatically expose product APIs or UI pages.

### Plugin Scope and Root Scope

Services in the backend system have two scopes:

- **Plugin scope** (default): an instance/context tailored to each plugin, suitable for loggers tagged with the plugin ID, databases, or plugin-isolated configuration. Modules receive services in the context of the plugin they extend.
- **Root scope**: an implementation shared across the entire backend instance, suited for global foundational capabilities. Root services can only depend on other root services. For example, **rootLogger** provides the base logger, whereas **logger** adds plugin context.

Do not assume all plugins share a single domain connection instance or data namespace simply because they all use **coreServices.database**. Service factories and plugin scopes establish usage context; storage design, data isolation, and access control still require proper configuration at their respective layers.

## 8. End-to-End Example: The DEVOPS_BACKSTAGE Self-Service Portal

Suppose an organization wants its **Service Details** page to show the owning team, documentation, a button to scaffold a service, and deployment status.

~~~mermaid
sequenceDiagram
  actor User as Developer
  participant FE as Frontend plugin / entity page
  participant CB as Catalog backend plugin
  participant CM as Catalog backend module
  participant SH as Service-health backend plugin
  participant CS as Core services
  User->>FE: Open payments service
  FE->>CB: Request entity metadata
  Note over CM,CB: Module already registered processor at startup
  CB->>CS: Use database, config, logger...
  CB-->>FE: owner, links, techdocs...
  FE->>SH: Request deployment health
  SH->>CS: Use auth/discovery/logger as needed
  SH-->>FE: Aggregated status
  FE-->>User: Render Catalog + Health + Templates/TechDocs links
~~~

Responsibility mapping:

| Requirement | Appropriate component | Explanation |
| --- | --- | --- |
| Add a card showing the owning team on the Catalog page | Frontend plugin/extension | Presents existing metadata in the UI |
| Store, process, and serve Software Catalog entities | Catalog backend plugin | Core server capability of Catalog |
| Normalize or enrich entity metadata during ingestion | Catalog backend module | Extends Catalog's pipeline via extension point |
| Create a repository-provisioning custom action in Software Templates | Scaffolder backend module | Registers an action into the running Scaffolder |
| Build an independent API aggregating CI/CD and deployment status | Internal backend plugin | Has its own domain, API, and server integrations |
| Log events, read config, schedule sync jobs | Core services | Shared technical capabilities injected via DI |
| Render documentation in TechDocs | TechDocs frontend + appropriate TechDocs backend | Frontend reads/renders, backend serves corresponding data flow |

When designing this flow, ownership metadata is normally declared in Catalog sources, such as **spec.owner** in the entity's **catalog-info.yaml**. The frontend consumes data already processed by the Catalog backend. Adding a module for metadata processing is only necessary when requirements exceed built-in features or configuration.

## 9. How to Choose the Right Component for a Requirement

Ask these questions in order:

1. **Only changing presentation or portal interaction?** Look at frontend plugins, frontend extensions, and app configuration.
2. **Need dedicated server capabilities, APIs, persistence, or integrations?** Look at a backend plugin.
3. **Need to plug a capability into a plugin that already exposes an extension point?** Use a backend module targeting that plugin, such as Catalog or Scaffolder.
4. **Do multiple plugins need a shared technical utility with a clear interface?** Use an existing core service or consider a custom service with a ServiceRef/factory.
5. **Can the requirement be met with existing configuration, extensions, or modules?** Prefer built-in mechanisms before building a new subsystem.

Comparison example: "Add a **Restart deployment** button to the entity page" belongs to a frontend extension at the UI layer; the restart action executes via a backend API with permission checks and Kubernetes/CD integration; if that action is designed as a reusable step in Software Templates, the right extension is a **Scaffolder backend module**. A single user-facing feature may span multiple components, each keeping its proper boundary.

## 10. Common Misconceptions

| Misconception | Correct understanding |
| --- | --- |
| "A plugin means both frontend and backend in a single package." | Frontend plugins and backend plugins are separate units; they may share a plugin ID while living in separate packages. |
| "A backend module is just a small backend plugin." | A module attaches to **one target plugin** and extends it via extension points; it does not own an independent server domain like a plugin. |
| "Core services can hold any shared business logic." | Core services are for infrastructure capabilities; domain logic with distinct boundaries belongs in plugins/APIs or properly designed libraries. |
| "Using coreServices means calling a global singleton directly." | Services are resolved via ServiceRef/factory; plugin scope differs from root scope. |
| "Frontend extensions and backend extension points are the same thing." | Frontend extensions assemble UI features; backend extension points open registration hooks for server-side modules. |
| "Backend plugins in the same process can freely import each other's internal services." | Plugin boundaries must stay independent; inter-plugin communication uses network/APIs and public contracts. |
| "With a module, you can modify an extension point at any time." | Registration through extension points happens during initialization, before the target plugin completes `init`. |

## 11. Applied Exercise

**Scenario:** The Platform team wants to add an "Engineering Scorecard" page to the portal. The page must display Catalog ownership info, CI pipeline results, and a button to create repositories via Software Templates. The team also wants Catalog to automatically apply ownership labels from an internal data source during entity processing.

**Design:**

1. The component responsible for rendering the Scorecard page and calling APIs.
2. The component providing an endpoint aggregating CI status if existing APIs are insufficient.
3. The component adding custom ownership processing rules to Catalog.
4. The component enabling Scaffolder to run a custom action inside templates.
5. The backend core services required and why.

**Solution hints:** (1) a frontend plugin or app extension; (2) a backend plugin for CI integration; (3) a Catalog backend module using the processing extension point; (4) a Scaffolder backend module using the actions extension point; (5) logger/config for observability and configuration, discovery/auth for proper API calls, database/scheduler if persistence or periodic sync is required. Any operation modifying infrastructure must enforce identity and permission checks on the server side.

## 12. Key Takeaways

- **Frontend plugin = what the user sees and interacts with.**
- **Backend plugin = which server capability owns the API and domain logic.**
- **Backend module = plugging extra behavior into an existing backend plugin via extension points.**
- **Core service = shared infrastructure provided by the backend via ServiceRef and dependency injection.**

These four components work together so the portal can evolve incrementally: Software Catalog holds metadata and ownership, Software Templates automate workflows, TechDocs publishes documentation, and internal plugins/extensions bring DevOps tools into one unified self-service experience.

## References

- [Backstage — Architecture overview](https://backstage.io/docs/overview/architecture-overview/)
- [Backstage — Frontend plugins](https://backstage.io/docs/frontend-system/architecture/plugins/)
- [Backstage — Building frontend plugins](https://backstage.io/docs/frontend-system/building-plugins/)
- [Backstage — Backend plugins](https://backstage.io/docs/backend-system/architecture/plugins/)
- [Backstage — Backend plugin modules](https://backstage.io/docs/backend-system/architecture/modules/)
- [Backstage — Backend extension points](https://backstage.io/docs/backend-system/architecture/extension-points/)
- [Backstage — Backend services](https://backstage.io/docs/backend-system/architecture/services/)
