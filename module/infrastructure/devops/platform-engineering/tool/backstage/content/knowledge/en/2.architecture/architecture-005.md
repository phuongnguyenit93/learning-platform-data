# The Role of Extension Points and Dependency Injection

## 1. Objectives and Context

In the **DEVOPS_BACKSTAGE** module, Backstage is used to build a developer portal connecting the **Software Catalog**, ownership metadata, **Software Templates**, and **TechDocs** into a self-service experience. When integrating CI/CD, Kubernetes, security tools, or internal workflows, platform teams often need to extend existing plugins and reuse foundational services such as configuration, logging, database, and the HTTP router. Two architectural mechanisms address these needs: **extension points** and **dependency injection (DI)**.

This lesson belongs to the **Architecture** chapter and focuses on Backstage's **backend system**. Backstage also has a frontend extension system with similar terminology, but its APIs and lifecycle differ; do not conflate the two systems merely because both use the words *extension* or *dependency*.

After this lesson, readers will be able to:

- Explain the roles of a backend plugin, backend module, service, service reference, service factory, and extension point.
- Distinguish between **injecting a shared capability** and **extending the behavior of a specific plugin**.
- Describe how Backstage initializes modules before their host plugin and passes dependencies into `init`.
- Write TypeScript examples declaring service dependencies, exposing extension points, and using a module to register extensions.
- Identify design pitfalls such as circular dependencies, specifying the wrong target plugin, duplicate extension registrations, and overly broad permissions.

## 2. Architectural Overview: Plugins, Modules, and Services

The Backstage backend is a collection of *backend features* wired into a **backend instance**. This instance is created via `createBackend()`, loads plugins, modules, and service factories, and orchestrates initialization.

| Component | Function | Example |
| --- | --- | --- |
| **Backend instance** | Assembles features and manages the lifecycle/DI container | Internal application backend created by `createBackend()` |
| **Backend plugin** | Provides standalone business capabilities or HTTP APIs | Catalog, Scaffolder, TechDocs, internal integration plugin |
| **Backend module** | Adds or customizes behavior of a target plugin | Adding an entity processor to Catalog, adding an action to Scaffolder |
| **Service** | Provides technical capabilities consumed via an interface | Logger, configuration, database, HTTP router, scheduler |
| **Service reference** | Typed identifier used to request a service | `coreServices.logger` |
| **Service factory** | Creates a service implementation and declares its dependencies | Factory creating a plugin-scoped logger |
| **Extension point** | Contract allowing modules to contribute to the plugin being extended | `catalogProcessingExtensionPoint` |

A plugin can request services to do its work while simultaneously exposing an extension point for external modules to add functionality:

~~~mermaid
flowchart TB
    APP["Backend instance<br/>createBackend()"]
    APP --> CAT["Catalog backend plugin"]
    APP --> MOD["Catalog backend module"]
    APP --> SF["Service factories / DI container"]
    MOD -- "deps: extension point ref" --> EP["Catalog processing extension point"]
    EP -- "implementation registered by plugin" --> CAT
    MOD -- "deps: service refs" --> SF
    CAT -- "deps: service refs" --> SF
    SF --> LOGGER["Logger"]
    SF --> CFG["Config"]
    SF --> DB["Database"]
~~~

In the diagram, the arrow from the module to the extension point represents requesting an interface to **register extensions**, not network communication or calling directly into Catalog's internal implementation. The backend instance is responsible for delivering the appropriate dependencies to each `init`.

## 3. What Problem Does Dependency Injection Solve?

**Dependency injection** is a technique where dependencies are provided externally rather than having a component locate or instantiate all its dependencies itself. Backstage uses service references as typed lookup keys and service factories to construct implementations.

If a plugin directly instantiates its own logger, database client, and HTTP router:

~~~ts
// Illustrates tight coupling; not the recommended Backstage API.
class DeploymentPlugin {
  private readonly logger = new SomeLogger();
  private readonly database = new SomeDatabaseClient();
}
~~~

The plugin becomes coupled to concrete classes, making it hard to swap configurations between development and production and hard to mock during testing. With DI, the plugin merely declares **what capabilities it needs**; the backend provides objects satisfying those interfaces.

### 3.1. Example: Receiving Core Services via `deps`

~~~ts
// plugins/platform-status-backend/src/plugin.ts
import {
  createBackendPlugin,
  coreServices,
} from '@backstage/backend-plugin-api';
import { Router } from 'express';

export const platformStatusPlugin = createBackendPlugin({
  pluginId: 'platform-status',
  register(env) {
    env.registerInit({
      deps: {
        logger: coreServices.logger,
        httpRouter: coreServices.httpRouter,
        config: coreServices.rootConfig,
      },
      async init({ logger, httpRouter, config }) {
        const router = Router();
        const environment = config.getOptionalString('app.title')
          ?? 'Developer Portal';

        router.get('/status', (_req, res) => {
          res.json({ portal: environment, status: 'ready' });
        });

        httpRouter.use(router);
        logger.info('platform-status plugin initialized');
      },
    });
  },
});
~~~

Meaning of key lines:

1. `createBackendPlugin` declares a plugin with a specific `pluginId`.
2. Inside `register`, the plugin declares an initialization callback via `env.registerInit`.
3. `deps` maps local parameter names to **service references**: logger, HTTP router, root config.
4. Backstage resolves the references and passes implementations into `init({ logger, httpRouter, config })`.
5. The plugin uses the supplied instances without calling `new` for logging or routing systems.

This is a structural backend plugin example assuming an appropriate backend package exists. In a real application, the endpoint must apply authentication/authorization policies appropriate to the Backstage version in use; a plugin's `ready` response also does not replace infrastructure-wide health checks.

### 3.2. Service References, Interfaces, and Service Factories

When core services do not cover a need, the platform team can define a custom service, such as formatting portal display labels:

~~~ts
// plugins/portal-labels-node/src/service.ts
import {
  createServiceRef,
} from '@backstage/backend-plugin-api';

export interface PortalLabelService {
  format(rawName: string): string;
}

export const portalLabelServiceRef =
  createServiceRef<PortalLabelService>({
    id: 'portal-labels.formatter',
  });
~~~

The reference both identifies the service (its ID must be unique) and binds the `PortalLabelService` type. It **does not create an implementation**. A factory can supply an implementation for that interface:

~~~ts
// plugins/portal-labels-backend/src/serviceFactory.ts
import {
  createServiceFactory,
  coreServices,
} from '@backstage/backend-plugin-api';
import { portalLabelServiceRef } from
  '@internal/plugin-portal-labels-node';

export const portalLabelServiceFactory = createServiceFactory({
  service: portalLabelServiceRef,
  deps: {
    logger: coreServices.logger,
  },
  factory({ logger }) {
    return {
      format(rawName: string): string {
        const result = rawName.trim().replace(/\s+/g, ' ');
        logger.debug('Normalized a portal label');
        return result;
      },
    };
  },
});
~~~

The package `@internal/plugin-portal-labels-node` in this example is an **illustrative name** for an internal library to be created and configured in the workspace. Consumers of the service declare `deps: { labels: portalLabelServiceRef }` and call `labels.format(...)` inside `init`. Integrators register the factory into the backend instance, e.g., `backend.add(portalLabelServiceFactory)`. If a service has no default factory and the app does not install an appropriate factory, startup fails because the dependency cannot be resolved.

A service factory can depend on other services. The backend builds the dependency graph, resolves each reference, and checks for missing implementations or **circular dependencies**. By swapping the factory in the app, you can change how the service is implemented while keeping the interface used by plugins unchanged.

### 3.3. Service Scopes: `plugin` and `root`

Backstage supports two main scopes:

| Scope | Lifecycle / served target | When to use |
| --- | --- | --- |
| `plugin` (default) | Each plugin receives its own instance scoped to that plugin; modules extending a plugin share the target plugin's scope | Plugin-tagged loggers, HTTP routers, plugin-scoped database services |
| `root` | A single implementation shared across the backend instance; initialized at the backend level | Root config, root logger, global foundational capabilities |

A `root` service factory may only depend on other `root` services; a `plugin` service factory may depend on both. For instance, `coreServices.logger` is a plugin-scoped logger, whereas `coreServices.rootLogger` operates at the root level. Avoid choosing `root` scope just to share business state between plugins: plugins must stay independent, and running multiple backend instances makes in-memory state unreliable.

**DI takeaway:** a service is a shared capability contract; a service reference is the key to request that capability; a service factory creates the implementation; and the backend instance acts as the *DI container*. This mechanism lets plugins and modules **consume technical capabilities**, rather than allowing modules to contribute new behavior into a plugin.

## 4. What Problem Do Extension Points Solve?

Suppose Catalog needs an extra company-specific metadata processor, or Scaffolder needs an action to create repositories following internal conventions. Modifying the source code of an existing plugin directly makes future Backstage upgrades hard to maintain. **Extension points** let a plugin publish an explicit extension contract so modules can plug in functionality where the plugin allows.

Key distinctions:

- **Extension points have their implementation registered by the owning plugin (or owning module in advanced extension cases)**—they are not created by service factories.
- **A module may only use extension points belonging to the plugin it extends.** The module must run inside the same backend instance as the target plugin.
- The plugin defines the extension surface, such as `addProcessor`, `addEntityProvider`, or `addAction`; modules invoke those methods to contribute capabilities.
- A plugin can expose multiple extension points, keeping each contract small and easier to version.
- Extension registration happens during **initialization**. Once a module's `init` finishes, the module does not continue interacting with the extension point as an arbitrary runtime configuration API.

Real-world examples in Backstage:

| Extended plugin | Example extension point | What a module can contribute |
| --- | --- | --- |
| Software Catalog | `catalogProcessingExtensionPoint` | Entity processors, entity providers, and Catalog processing customizations per specific APIs |
| Scaffolder | `scaffolderActionsExtensionPoint` | Custom actions for Software Templates |
| Internal plugin | Custom `portalLinksExtensionPoint` | Links to CI dashboards, DevOps tools, or documentation per organizational policy |

For Catalog or Scaffolder, verify exact API names and packages against your installed version. The next section uses a simple internal plugin to make the relationship between extension points and DI explicit.

## 5. End-to-End Example: DevOps Tool Links Plugin

The platform team wants a `platform-links` backend plugin that exposes a list of DevOps tools used in the portal. Other teams can contribute new links without modifying the plugin directly. The example has three parts: declaring the **extension point contract**, implementing the **plugin providing the extension point**, and writing a **module consuming the extension point**.

### 5.1. Defining the Extension Point in a `-node` Library

~~~ts
// plugins/platform-links-node/src/extensionPoints.ts
import { createExtensionPoint } from '@backstage/backend-plugin-api';

export interface PortalLink {
  id: string;
  title: string;
  url: string;
}

export interface PortalLinksExtensionPoint {
  addLink(link: PortalLink): void;
}

export const portalLinksExtensionPoint =
  createExtensionPoint<PortalLinksExtensionPoint>({
    id: 'platform-links.links',
  });
~~~

`createExtensionPoint<T>` defines a **typed extension point reference** with a unique `id`. Unlike `createServiceRef<T>`, this function has no associated factory. The `-node` library separates the contract from the plugin implementation package so modules can import the interface/reference without directly depending on the backend plugin.

### 5.2. Plugin Registering the Extension Point Implementation

~~~ts
// plugins/platform-links-backend/src/plugin.ts
import {
  createBackendPlugin,
  coreServices,
} from '@backstage/backend-plugin-api';
import { Router } from 'express';
import {
  portalLinksExtensionPoint,
  type PortalLink,
} from '@internal/plugin-platform-links-node';

export const platformLinksPlugin = createBackendPlugin({
  pluginId: 'platform-links',
  register(env) {
    const links = new Map<string, PortalLink>();

    env.registerExtensionPoint(portalLinksExtensionPoint, {
      addLink(link) {
        if (links.has(link.id)) {
          throw new Error('Duplicate portal link: ' + link.id);
        }
        links.set(link.id, link);
      },
    });

    env.registerInit({
      deps: {
        logger: coreServices.logger,
        httpRouter: coreServices.httpRouter,
      },
      async init({ logger, httpRouter }) {
        const router = Router();
        router.get('/links', (_req, res) => {
          res.json(Array.from(links.values()));
        });
        httpRouter.use(router);
        logger.info('Registered ' + links.size + ' portal links');
      },
    });
  },
});
~~~

In this example, **the plugin owns the `links` data and duplicate-ID validation logic**. `env.registerExtensionPoint` grants modules permission to call `addLink`; `env.registerInit` uses DI to obtain the logger and HTTP router. The plugin does not need to import any of the modules contributing links. A link list is static configuration-like data suitable for startup collection; if dynamic data management or multi-replica consistency is needed, design a durable data store instead of treating an in-memory `Map` as shared storage.

The `GET /links` endpoint is an academic example. In real deployments, validate URL formats, returned data, sign-in/authorization policies, and how Backstage enforces HTTP router authentication in that version.

### 5.3. Module Using an Extension Point and a Service Together

~~~ts
// plugins/platform-links-backend-module-devops/src/module.ts
import {
  createBackendModule,
  coreServices,
} from '@backstage/backend-plugin-api';
import { portalLinksExtensionPoint } from
  '@internal/plugin-platform-links-node';

export const platformLinksModuleDevops = createBackendModule({
  pluginId: 'platform-links',
  moduleId: 'devops',
  register(env) {
    env.registerInit({
      deps: {
        links: portalLinksExtensionPoint,
        logger: coreServices.logger,
      },
      async init({ links, logger }) {
        links.addLink({
          id: 'ci',
          title: 'CI Dashboard',
          url: 'https://ci.example.com',
        });
        links.addLink({
          id: 'observability',
          title: 'Observability',
          url: 'https://metrics.example.com',
        });
        logger.info('Installed DevOps links');
      },
    });
  },
});
~~~

Points to observe:

- `pluginId: 'platform-links'` specifies which plugin the module extends. `moduleId: 'devops'` distinguishes this module from other modules for the same plugin.
- `links: portalLinksExtensionPoint` is an **extension point dependency**, used to **register contributions** via `addLink`.
- `logger: coreServices.logger` is a **service dependency**, used to **consume a shared utility** via `logger.info`.
- Both are declared in `deps` and injected by Backstage into `init`, yet they come from different providers and serve different purposes.
- The module does not instantiate `platformLinksPlugin` manually, never touches the internal `Map`, and does not dictate how the plugin serves the links.

The `@internal/...` packages and example URLs above are illustrative only. In production, create the corresponding packages, export `index.ts`, declare workspace dependencies, and use internal domains. The example focuses on the backend; rendering links on a web page requires a corresponding frontend/plugin calling the API or another UI delivery mechanism.

### 5.4. Installing the Plugin and Module into the Backend Instance

~~~ts
// packages/backend/src/index.ts (assembly illustration)
import { createBackend } from '@backstage/backend-defaults';
import platformLinksPlugin from '@internal/plugin-platform-links-backend';
import platformLinksModuleDevops from
  '@internal/plugin-platform-links-backend-module-devops';

const backend = createBackend();
backend.add(platformLinksPlugin);
backend.add(platformLinksModuleDevops);
backend.start();
~~~

The example assumes the packages provide matching default exports, such as `export { platformLinksPlugin as default } from './plugin'`. A backend can also use `backend.add(import('package-name'))` when packages follow the default-export convention. Adding a module **does not automatically install** the target plugin; both plugin and module must exist in the same backend instance.

## 6. Initialization Order Determines Why Extension Points Work

Backstage distinguishes two notable phases: **register** (registering features, extension points, and init callbacks) and **init** (resolving dependencies and running initialization logic). The register phase prepares contracts; the init phase performs contributions.

~~~mermaid
sequenceDiagram
    participant B as Backend instance
    participant P as platform-links plugin
    participant M as devops module
    participant D as DI container
    B->>P: register(env)
    P->>B: registerExtensionPoint + registerInit
    B->>M: register(env)
    M->>B: registerInit
    Note over B,M: Diagram shows dependency ordering, not a guaranteed register order across all features
    B->>D: Resolve service refs and extension point refs
    D-->>M: links extension point + logger
    B->>M: init()
    M->>P: addLink(ci), addLink(observability)
    M-->>B: Module init complete
    D-->>P: logger + httpRouter
    B->>P: init()
    P->>P: Read registered links
    P-->>B: Plugin init complete
~~~

**Critical guarantee:** every module extending a plugin finishes initialization (including Promises returned by `init`) **before** the target plugin's `init` runs. Thus, the plugin can read all actions, processors, or links registered by modules by the time the plugin starts initializing. Do not assume a fixed initialization order among peer modules unless an explicit system-supported dependency dictates it.

If a module attempts to call `links.addLink` from a timer or request **after** `init` has completed, that behavior violates the backend system's extension point contract. Dynamic updates should instead use an API/service or a dedicated datastore and runtime workflow.

## 7. How Do Extension Points Differ from Services and DI?

Because extension points also appear in `deps`, newcomers often mistake them for services under another name. The table separates the two contracts from an architectural standpoint:

| Criterion | Service + dependency injection | Extension point |
| --- | --- | --- |
| Purpose | Lets a component **consume a capability** | Lets a module **contribute to/customize** a plugin's behavior |
| Reference | `createServiceRef<T>()` | `createExtensionPoint<T>()` |
| Implementation source | Service factory, possibly with a default factory | Owning plugin/module registers via `registerExtensionPoint` |
| Provisioning mechanism | DI container resolves the reference and creates a scoped service instance | Backstage passes the owner-registered extension point implementation to relevant modules |
| Scope | `plugin` or `root`; eligible plugins/modules can consume | Module extends a single target plugin within the same backend instance |
| Timing of use | Throughout plugin/module execution per service lifecycle | Register extensions during `init`, before the target plugin's `init` |
| Examples | `coreServices.logger`, `coreServices.database` | `catalogProcessingExtensionPoint`, `scaffolderActionsExtensionPoint` |
| Swapping implementation | Register or override the corresponding service factory | Owner evolves the implementation and extension point contract; modules contribute via that API |

**The two concepts complement rather than exclude each other:** a module often uses DI for logger/config and an extension point to register a processor/action. The owning plugin also uses DI to obtain a router/database when processing contributions from modules.

### A Pragmatic Selection Rule

- If multiple features need to **invoke a shared technical operation** such as formatting metadata, reading config, or emitting events, consider a **service interface + service factory**.
- If you want a plugin to **allow other teams to add handlers/actions/providers/processors** at controlled hook points, design an **extension point** and **module**.
- If only static values are needed, use **configuration** instead of inventing a new extension API.
- If two independent plugins need runtime interaction, consider **HTTP/API clients, events, or supported communication mechanisms**—never assume extension points enable cross-plugin runtime calls.

## 8. Applying These Patterns to Catalog, Scaffolder, TechDocs, and DevOps Integrations

### 8.1. Catalog: Adding Entity Processing

This short example uses Backstage's actual `catalogProcessingExtensionPoint`:

~~~ts
import {
  createBackendModule,
  coreServices,
} from '@backstage/backend-plugin-api';
import { catalogProcessingExtensionPoint } from
  '@backstage/plugin-catalog-node';
import { CompanyEntityProcessor } from './CompanyEntityProcessor';

export const catalogModuleCompany = createBackendModule({
  pluginId: 'catalog',
  moduleId: 'company-metadata',
  register(env) {
    env.registerInit({
      deps: {
        catalog: catalogProcessingExtensionPoint,
        logger: coreServices.logger,
      },
      async init({ catalog, logger }) {
        catalog.addProcessor(new CompanyEntityProcessor(logger));
      },
    });
  },
});
~~~

Here `CompanyEntityProcessor` is an illustrative class **that must implement Catalog's `EntityProcessor` contract**. When the module is installed in the backend alongside the Catalog plugin, it registers the processor with Catalog before Catalog completes initialization. The module can inject internal metadata rules into the entity processing pipeline, while the processor itself must be built and tested to avoid dropping ownership info or generating invalid relations.

### 8.2. Scaffolder: Adding Actions for Software Templates

A Scaffolder module can use `scaffolderActionsExtensionPoint` to add an action such as `company:ci:createPipeline`. Software Templates then reference the action ID in `steps[].action`. Inside the action, you can use DI-injected services such as logger, config, URL reader, or registered API clients.

The distinction is that the **extension point registers the action**; when a user runs a template, **Scaffolder executes the action** according to workflow logic and granted permissions. Do not confuse startup action registration with repeated runtime action execution per user request.

### 8.3. TechDocs, Internal Plugins, and Identity

Plugins related to TechDocs, identity management, or DevOps tools may offer their own extension APIs and services depending on version and design. Platform teams should favor officially documented extension points over relying on internal package details. For needs like authentication, custom authorization, or observability integration, separate:

1. **Integration registration rules** at startup, typically via modules/extension points.
2. **Secret and configuration retrieval mechanisms**, typically via services or secret management systems.
3. **Request-time permission checks**, enforced in the plugin, API, and target system.

A module successfully registering an integration does not mean portal users automatically gain access to Jenkins, Kubernetes, cloud accounts, or private data.

## 9. Designing Maintainable and Secure Extension APIs

### 9.1. Keep Extension Points Small and Document Conflict Rules

Favor focused interfaces such as `addProcessor` or `addAction` over a single extension point bundling dozens of unrelated operations. The owning plugin must define behavior when multiple modules register the same ID: reject duplicates, prioritize one source, or allow multiple handlers in controlled order. In the `platform-links` example, duplicate `link.id` values are rejected immediately in `addLink`.

If only **a single implementation** is allowed (e.g., a task runner), the API can be `setTaskRunner` and throw if a second module attempts to overwrite it. Changing an extension point contract is a breaking API change for modules; if non-backward-compatible, consider publishing a new version and migrating modules incrementally.

### 9.2. Keep Dependencies Explicit

Every dependency in `deps` should have a clear purpose. If a module needs a database to persist config, request the appropriate service via DI; if it only contributes a processor, avoid creating database or HTTP clients at the module level unnecessarily. Avoid using `root` services for domain state, especially in multi-replica deployments.

### 9.3. Authentication, Authorization, and Secrets

Extension points allow modules to register logic that runs with backend privileges. Therefore, **module code is trusted code in the backend deployment** and must undergo code review, dependency version pinning, package source verification, and network/secret access controls. Additionally:

- Never allow users to pass arbitrary URLs or parameters for the backend to call externally without proper validation, access policies, and SSRF protection.
- Never store tokens/credentials in Catalog metadata, Software Templates, or logs; retrieve credentials from managed secret stores and configuration.
- Ensure sensitive actions enforce authorization at execution time and least privilege on the target system, even if frontend forms hide the action.
- Log module/action registration results and failures without leaking sensitive data.

### 9.4. Lifecycle and Multi-Replica Support

Extension points are meant for assembling **configuration/capabilities at startup**. Registering an action or provider once is not a runtime event queue. For state that must survive restarts and be shared across replicas, choose a proper storage/database or external service. Consider unit/integration testing plugins and modules independently with `@backstage/backend-test-utils`, mocking service dependencies as needed.

## 10. Common Failure Analysis

| Symptom | Common cause | How to inspect / fix |
| --- | --- | --- |
| Backend fails to start because a service is missing | A service ref is requested without a factory/default factory | Check `deps`, whether the factory is added to the backend, and matching package IDs/types |
| Circular dependency reported on bootstrap | Two or more service factories depend on each other | Inspect the `deps` graph and split interfaces/structures to break the cycle |
| Module lacks expected extension point | Wrong `pluginId`, wrong package/node ref, target plugin not installed, or plugin does not expose that point | Verify target plugin and module are in the same backend instance and check extension point exports |
| Two modules cause a registration error | Duplicate action/processor ID or singleton conflict per plugin rules | Identify which modules register it, standardize IDs, or adjust conflict rules |
| Plugin does not see contributions | Registered after `init`, module not installed, or wrong hook used | Register directly inside the module's `init` and confirm startup succeeds |
| Logger or database has an unexpected context | Confusion between `root` and `plugin` scope | Inspect `createServiceRef` and scope; modules inherit the scope of the plugin they extend |
| Template invokes action but fails with permission denied | Action registered without runtime authorization checks | Check Backstage permission policy, backend credentials, and target tool permissions |
| Plugin works locally but fails with multiple replicas | Business state kept in single-process memory | Move state to shared/persistent storage and design for concurrency |

When investigating startup failures, read the **first error message** regarding unresolved services/extension points, plugin IDs, or registration conflicts. Subsequent errors are often merely downstream consequences of an uninitialized dependency.

## 11. Guided Practice Exercise

Design a **backend module for DEVOPS_BACKSTAGE** that adds a Scaffolder action to create a standardized CI pipeline for the platform team while using logger and configuration services:

1. Identify the target plugin (`scaffolder`), module ID, and appropriate extension point.
2. Diagram the flow from `backend.add(module)` through module action registration to Scaffolder startup.
3. Write a `createBackendModule` skeleton whose `deps` include the extension point and `coreServices.logger`; describe additional dependencies the action needs to call the CI API.
4. Distinguish the **startup action registration** step from the **action execution** step when a user runs a Software Template.
5. Specify where input validation, token management, permission checks, retries, and auditing occur when the CI API fails.
6. Describe how to test that the module registers the action exactly once, ID conflicts are handled explicitly, and the action never leaks tokens in logs or responses.

**Target outcome:** be able to answer "Why does a module use an extension point, why does it still need DI, who provides the implementation, and when is each dependency used?", and apply that distinction to extend Catalog, Software Templates, and DevOps integrations maintainably.

## References

- [Backstage – Backend System](https://backstage.io/docs/backend-system/)
- [Backstage – Backend System Architecture](https://backstage.io/docs/backend-system/architecture/)
- [Backstage – Backend Services](https://backstage.io/docs/backend-system/architecture/services/)
- [Backstage – Backend Plugin Extension Points](https://backstage.io/docs/backend-system/architecture/extension-points/)
- [Backstage – Plugin Modules](https://backstage.io/docs/backend-system/architecture/modules/)
- [Backstage – Building Backend Plugins and Modules](https://backstage.io/docs/backend-system/building-plugins-and-modules/)
- [Backstage – Backend Plugins](https://backstage.io/docs/backend-system/architecture/plugins/)
