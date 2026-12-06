# Using an Extension Point to Add Functionality to a Plugin

## Learning Objectives

After this lesson, you will be able to:

1. Explain why a backend plugin exposes an extension point to allow modules to add behavior.
2. Design an extension point interface and create a reference with createExtensionPoint.
3. Register an extension point implementation in a plugin's register callback.
4. Write a backend module with createBackendModule and consume an extension point via deps.
5. Understand the initialization order between modules and plugins, along with the timing limits for registering extensions.
6. Organize packages so modules depend on the node library exposing the extension point rather than importing the plugin implementation.
7. Choose between a direct extension point and a factory-based extension point.
8. Test a plugin together with modules and handle common errors.

> **DEVOPS_BACKSTAGE Context:** A developer portal combines the Software Catalog, ownership metadata, Software Templates, and TechDocs into a self-service experience, while integrating DevOps tools, identity management, and safe deployments. Backend extension points enable the Platform Engineering team to keep the plugin core stable while integration teams add providers, processors, actions, or adapters through backend modules. The running example in this lesson is the Release Insights plugin, which allows modules to register service release information sources.

## 1. Why Are Extension Points Needed?

A backend plugin typically owns a core capability, yet each organization may want to customize how that capability works.

For example, the Release Insights plugin needs to display the latest version of a Component. Different organizations may fetch release data from:

- GitHub Releases.
- GitLab Releases.
- A container registry.
- An internal artifact system.
- A custom release management platform.

If the plugin directly imported every provider, it would need to know about each system, SDK, and credential configuration. This bloats the plugin core and makes it difficult to upgrade and test.

A backend extension point establishes a contract for modules to contribute implementations. The plugin defines the capability to be extended; the module provides an implementation suited to the deployment environment.

```mermaid
flowchart TD
    PLUGIN[Release Insights plugin]
    EP[ReleaseSourcesExtensionPoint]
    MOD1[GitHub release module]
    MOD2[GitLab release module]
    MOD3[Internal registry module]
    PLUGIN --> EP
    MOD1 -->|register source| EP
    MOD2 -->|register source| EP
    MOD3 -->|register source| EP
    EP --> REGISTRY[Provider registry]
    REGISTRY --> API[Plugin init and HTTP API]
```

An extension point is appropriate when you want to allow modules to add behavior within the same backend instance. It prevents the plugin from directly depending on each provider's package.

## 2. What Is an Extension Point?

An extension point is a typed reference representing an extension contract exposed by a backend plugin.

It resembles a service reference in that it encapsulates an interface and an ID. However, there are important differences:

| Characteristic | Backend service | Backend extension point |
| --- | --- | --- |
| Who provides it | Service factory | Plugin owning the extension point |
| Who consumes it | Plugin or module declaring the dependency | Modules extending the owning plugin |
| How it resolves | Backend looks up a service factory | Plugin registers the implementation in register |
| Purpose | Provide a shared capability | Add behavior to a specific plugin |
| Scope | Follows service scope | Only modules extending the owning plugin can use it |

An extension point is not a frontend extension. Frontend extensions belong to the Frontend System and use a different API such as createExtension from @backstage/frontend-plugin-api. This lesson focuses on the new backend system.

A plugin's extension point can only be consumed by modules extending that exact plugin. A module cannot arbitrarily pull an extension point from another plugin and attach it to a plugin it does not extend.

## 3. Designing the Interface and Creating an Extension Point

First, define the interface that the plugin expects modules to provide. The interface should describe the required capability without coupling to a specific provider's SDK.

For example, Release Insights needs to receive release sources:

```ts
export interface ReleaseInfo {
  version: string;
  releasedAt: string;
  url?: string;
}

export interface ReleaseSource {
  id: string;

  getLatestRelease(
    entityRef: string,
  ): Promise<ReleaseInfo | undefined>;
}

export interface ReleaseSourcesExtensionPoint {
  addSource(source: ReleaseSource): void;
}
```

Create the reference using createExtensionPoint from @backstage/backend-plugin-api:

```ts
import { createExtensionPoint } from '@backstage/backend-plugin-api';

export const releaseSourcesExtensionPoint =
  createExtensionPoint<ReleaseSourcesExtensionPoint>({
    id: 'release-insights.sources',
  });
```

In this example:

- ReleaseSource is the interface that a provider must implement.
- ReleaseSourcesExtensionPoint is the interface that the plugin exposes to modules.
- addSource is the operation for a module to register a provider.
- release-insights.sources is the ID identifying the extension point in backend wiring.

You should namespace IDs by plugin and purpose, avoiding generic names like providers or extensions that easily collide and are unclear.

### 3.1. Which package should hold the extension point?

A plugin's extension point should be exported from a node library package, such as an internal package named @internal/plugin-release-insights-node.

Suggested package structure:

```text
plugins/
├── release-insights-node/
│   └── src/
│       ├── types.ts
│       ├── extensionPoints.ts
│       └── index.ts
├── release-insights-backend/
│   └── src/
│       ├── plugin.ts
│       └── index.ts
└── release-insights-backend-module-github/
    └── src/
        ├── module.ts
        └── index.ts
```

The node library package publishes the interfaces and extension point. The backend plugin imports this reference to register the implementation; the backend module also imports from the node package to consume the reference.

Example entry point of the node package:

```ts
export type {
  ReleaseInfo,
  ReleaseSource,
  ReleaseSourcesExtensionPoint,
} from './types';

export { releaseSourcesExtensionPoint } from './extensionPoints';
```

Organizing packages this way avoids having the module depend directly on the backend plugin package, reduces the risk of pulling in a duplicate plugin installation, and gives the extension API an independent lifecycle.

## 4. Plugin Registering the Implementation with registerExtensionPoint

The plugin must register the extension point implementation inside the register callback. A common approach is to store providers in a registry shared between register and init.

Example:

```ts
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';
import { releaseSourcesExtensionPoint } from '@internal/plugin-release-insights-node';
import type { ReleaseSource } from '@internal/plugin-release-insights-node';
import { createReleaseRouter } from './router';

export const releaseInsightsPlugin = createBackendPlugin({
  pluginId: 'release-insights',

  register(env) {
    const sources = new Map<string, ReleaseSource>();

    env.registerExtensionPoint(
      releaseSourcesExtensionPoint,
      {
        addSource(source) {
          if (sources.has(source.id)) {
            throw new Error(
              'Release source already registered: ' + source.id,
            );
          }

          sources.set(source.id, source);
        },
      },
    );

    env.registerInit({
      deps: {
        logger: coreServices.logger,
        httpRouter: coreServices.httpRouter,
      },

      async init({ logger, httpRouter }) {
        const installedSources = Array.from(sources.values());

        logger.info('Release sources registered', {
          count: installedSources.length,
          ids: installedSources.map(source => source.id),
        });

        const router = createReleaseRouter(installedSources);
        httpRouter.use(router);
      },
    });
  },
});
```

The router helper used by the plugin above can return the list of installed providers:

```ts
import { Router } from 'express';
import type { ReleaseSource } from '@internal/plugin-release-insights-node';

export function createReleaseRouter(sources: ReleaseSource[]) {
  const router = Router();

  router.get('/sources', (_req, res) => {
    res.json(sources.map(source => source.id));
  });

  return router;
}
```

The plugin does two things:

1. registerExtensionPoint exposes the implementation that modules can call. In the example, the implementation receives a provider and stores it in a Map.
2. registerInit reads the registered providers and initializes the rest of the plugin.

The Map lives inside the closure of the register callback, so both the extension point implementation and the init function can access the same registry.

### 4.1. Why can the plugin read the registry inside init?

The backend guarantees that all modules extending a plugin complete their initialization before that plugin's init runs. Therefore, when Release Insights' init starts, modules have already called addSource and the registry contains all providers.

Once a module's init completes, the module cannot continue interacting with the extension point during runtime. An extension point is a startup extension configuration mechanism; it is not an event bus or a dynamic API for adding providers at arbitrary times.

## 5. Module Consuming an Extension Point via deps

A module is created with createBackendModule. The module declares its target plugin via pluginId, identifies itself via moduleId, and then adds the extension point to registerInit's deps.

Example module providing a GitHub Releases source:

```ts
import {
  coreServices,
  createBackendModule,
} from '@backstage/backend-plugin-api';
import { releaseSourcesExtensionPoint } from '@internal/plugin-release-insights-node';
import { GitHubReleaseSource } from './GitHubReleaseSource';

export const releaseInsightsGitHubModule = createBackendModule({
  pluginId: 'release-insights',
  moduleId: 'github-release-source',

  register(env) {
    env.registerInit({
      deps: {
        releaseSources: releaseSourcesExtensionPoint,
        config: coreServices.rootConfig,
        logger: coreServices.logger,
      },

      async init({ releaseSources, config, logger }) {
        const source = new GitHubReleaseSource({
          config,
          logger,
        });

        releaseSources.addSource(source);

        logger.info('GitHub release source registered');
      },
    });
  },
});
```

In deps:

- releaseSources is the extension point the module wants to use.
- config and logger are core services injected as regular dependencies.
- init receives both the extension point instance and the service instances.

This is a key difference from plugin init: a module can declare extension points in deps alongside service references. Plugin init typically receives service references; the plugin owns the extension point and reads contributions through a registry managed by the plugin itself.

### 5.1. Exporting the module and installing it in the backend

Each module package usually exports the module instance as its default export:

```ts
// src/index.ts
export {
  releaseInsightsGitHubModule as default,
} from './module';
```

Install the plugin and module in the same backend instance:

```ts
import { createBackend } from '@backstage/backend-defaults';
import { releaseInsightsPlugin } from '@internal/plugin-release-insights-backend';

const backend = createBackend();

backend.add(releaseInsightsPlugin);

backend.add(
  import('@internal/plugin-release-insights-backend-module-github'),
);

backend.start();
```

A module must be installed in the same backend instance as the plugin it extends. A module extends only one target plugin, though it can consume multiple extension points exposed by that plugin.

## 6. Initialization Order and Lifecycle

Both backend modules and plugins have init callbacks. The backend ensures that a plugin's modules finish init before the target plugin's init executes.

```mermaid
sequenceDiagram
    participant B as Backend
    participant M as GitHub module
    participant P as Release Insights plugin
    B->>M: Resolve module dependencies
    B->>M: Run module init
    M->>P: releaseSources.addSource(provider)
    M-->>B: Module init resolved
    B->>P: Run plugin init
    P->>P: Read registered providers
    P->>P: Build router and runtime
    P-->>B: Plugin init resolved
    B->>B: Serve requests
```

This ordering allows the plugin to read the registry populated by the modules.

Key consequences to remember:

- A module must complete all registrations within its init promise.
- The plugin should only read the registry after the module registration step completes.
- Do not keep a timer or startup callback that continues calling the extension point after init.
- If a module init rejects, module/backend startup may fail depending on how errors are handled.
- An uninstalled module contributes no providers; the plugin must handle an empty registry.

### 6.1. Modules can use services of the target plugin

A module can depend on services of the plugin it extends. For plugin-scoped services, the module receives the exact same instance that the target plugin will receive later, scoped to the target plugin's pluginId (the pluginId declared by the module).

This is useful when a module needs the same database, router, or plugin-specific service. However, the module should still use extension points for the extension contract and only use services when appropriately exposed by the plugin.

## 7. Multiple Modules, Multiple Extension Points, and Conflict Control

A plugin can expose multiple extension points, for example:

- release-insights.sources to add release sources.
- release-insights.enrichers to enrich metadata.
- release-insights.filters to filter results by organizational rules.

A single module can consume multiple extension points of the same plugin if the extensions are related. Extension points and core services can be combined in the same deps object.

When designing a registry, define clear conflict rules:

- Provider IDs must be unique.
- Two modules registering the same ID must produce a clear error or follow a defined override policy.
- Provider order should not dictate results unless there is an explicit priority contract.
- The plugin must handle the case where no providers are registered.
- If one provider fails while fetching data, log it and return an appropriate error without breaking unrelated results.

Example duplicate ID check:

```ts
const providers = new Map<string, ReleaseSource>();

function addSource(source: ReleaseSource): void {
  if (providers.has(source.id)) {
    throw new Error('Duplicate release source: ' + source.id);
  }

  providers.set(source.id, source);
}
```

Do not silently overwrite an existing provider. If overrides are allowed, explicitly define which module has override authority and how ordering is determined.

## 8. Factory-Based Extension Points

Simple registration passes a single shared implementation to all modules. In some cases, a plugin wants to create a separate implementation per module or needs to know which module registered an implementation.

In that case, use the registerExtensionPoint overload accepting an options object with extensionPoint and factory.

The factory receives an ExtensionPointFactoryContext. This context provides reportModuleStartupFailure to report startup errors attributed to the module that supplied the extension.

Illustrative example:

```ts
import type { ExtensionPointFactoryContext } from '@backstage/backend-plugin-api';

type RegisteredSource = {
  source: ReleaseSource;
  context: ExtensionPointFactoryContext;
};

const registeredSources: RegisteredSource[] = [];

env.registerExtensionPoint({
  extensionPoint: releaseSourcesExtensionPoint,

  factory: context => ({
    addSource(source) {
      registeredSources.push({
        source,
        context,
      });
    },
  }),
});
```

In this example, registeredSources is an array typed as { source: ReleaseSource; context: ExtensionPointFactoryContext } declared in the register closure. The plugin can store the context alongside the provider. If provider initialization fails during plugin init, the plugin can attribute the error to the module that provided it:

```ts
import { assertError, ForwardedError } from '@backstage/errors';

for (const entry of registeredSources) {
  try {
    await initializeSource(entry.source);
  } catch (error: unknown) {
    assertError(error);

    entry.context.reportModuleStartupFailure({
      error: new ForwardedError(
        'Failed to initialize release source',
        error,
      ),
    });
  }
}
```

This mechanism is useful when a plugin manages multiple independent extensions and wants to attribute failures to the right module. If the plugin only needs to store a simple list of providers, the direct registerExtensionPoint overload is usually easier to read and less complex.

## 9. Designing Durable Extension Points

An extension point is a public API that a plugin must maintain. A published interface affects every module using it.

Design principles:

### 9.1. Small and focused interfaces

Prefer multiple small extension points with few methods over one large extension point with unrelated responsibilities. For example, separate source registration from result enrichment if the two responsibilities have different lifecycles.

### 9.2. Prefer add-only extensibility

Modules are installed intentionally. When a module is removed, its contributions are no longer registered. Therefore, an extension point usually only needs addSource or addProcessor; removeSource is rarely necessary.

### 9.3. Clearly distinguish singleton vs. multi-provider

If multiple modules may contribute, use an addX method and a registry. If only one module is allowed to replace default behavior, use setX and throw an error if multiple modules attempt to register.

### 9.4. Establish error and duplicate ID rules

Define how to handle duplicate IDs, failing providers, unresponsive providers, and missing configuration. Do not allow one module to silently corrupt data or behavior of another module.

### 9.5. Versioning and breaking changes

If an incompatible interface change is needed, deprecate the old extension point and create a new extension point with a different ID, such as release-insights.sources.v2. Do not silently change method signatures already used by external modules.

### 9.6. Do not expose internal implementations

Export only the necessary interfaces and references from the node library package. Do not export an internal Map, database model, or private plugin class just so modules can intervene directly.

### 9.7. Treat modules as trusted backend code

A backend module runs inside the backend instance and can use injected services, including services with access to data or external systems. An extension point is purely a contract to register implementations; it does not sandbox modules and does not automatically authorize actions performed by a provider.

Only install modules from reviewed sources. Inspect dependencies, credentials, network destinations, and provider permissions. The plugin must still enforce backend permission checks before returning data or performing side effects; do not rely on a module being installed to assume all its operations are permitted.

## 10. Extension Points, Configuration, and Plugin Options

Not every customization requires an extension point.

| Extension mechanism | Use when | Example |
| --- | --- | --- |
| Static configuration | Tuning values or toggling built-in behavior | Refresh interval, feature flag |
| Plugin options | Configuring a plugin instance during backend registration | Selecting operating mode or defaults |
| Backend extension point | Modules need to contribute implementations or behavior | Adding a GitHub/GitLab release provider |
| Backend service | Shared capability provided by the backend | Logger, database, HTTP router |
| Frontend extension | Adding UI contributions in the Frontend System | Adding a tab or page to the frontend app |

An extension point is not a replacement for configuration. If you only need to change a URL or refresh interval, configuration is usually simpler. If you need to inject a new implementation into a plugin without modifying the core plugin, an extension point is a better fit.

Also, do not confuse backend extension points with frontend system extensions. The two mechanisms have different APIs, lifecycles, and purposes.

## 11. Testing Plugins and Modules

Testing should cover two layers:

1. The plugin without any extension modules.
2. The plugin with a module that has registered an extension implementation.

Backstage provides startTestBackend and mock services in @backstage/backend-test-utils. An integration test can install the plugin together with the module as features in the backend test harness.

Example structure:

```ts
import { startTestBackend } from '@backstage/backend-test-utils';
import { releaseInsightsPlugin } from './plugin';
import { releaseInsightsGitHubModule } from '../module';

describe('release insights extensions', () => {
  it('loads a source contributed by a backend module', async () => {
    const { server } = await startTestBackend({
      features: [
        releaseInsightsPlugin,
        releaseInsightsGitHubModule,
      ],
    });

    expect(server).toBeDefined();
  });
});
```

This test verifies that the plugin and module can start together in the backend harness. To test route responses, tests must send credentials matching the application's HTTP router auth policy; do not make production routes unauthenticated just to simplify testing.

Additional test cases:

- No modules installed: the plugin still starts and handles an empty registry.
- One module installed: the provider appears exactly once.
- Two different modules installed: both providers are received.
- Two modules register the same ID: the backend reports an error per the designed rule.
- Module init fails: the error is logged or attributed to the appropriate module.
- Provider external API call fails: the plugin returns a controlled error.
- Module removed from backend: the provider no longer appears after restart.

Tests should verify both the extension point contract and the plugin's final behavior. Checking only that a module compiles does not prove the provider was registered or used.

## 12. Common Errors and Troubleshooting

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Module cannot resolve extension point | Plugin did not register the reference or module points to wrong ID | Check createExtensionPoint and registerExtensionPoint |
| Module imports plugin but hits duplicate package error | Module depends directly on the backend plugin package | Import the extension point from the node library package |
| Plugin init does not see provider | Module not installed in same backend or init did not finish registration | Check backend.add and the module init promise |
| TypeScript rejects extension point in deps | Wrong interface or incorrect reference import | Check generic type and package exports |
| Provider registered twice | Multiple modules use the same ID | Add duplicate check and unique ID convention |
| Extension point does not work after startup | Calling extension point after module init | Use extension points only during startup registration |
| Module extends the wrong plugin | pluginId does not match the plugin owning the extension point | Use the exact pluginId of the target plugin |
| Failing provider breaks plugin startup | Startup errors not attributed by module | Consider factory-based extension point and reportModuleStartupFailure |
| Interface change breaks older modules | Breaking change without versioning | Deprecate the old extension point and create a v2 |
| Using an extension point for a simple config value | Wrong extension mechanism chosen | Use app-config or plugin options |

## 13. Hands-on Practice: Adding a GitHub Release Provider

**Context:** DEVOPS_BACKSTAGE has a Release Insights plugin showing the latest release for each Component. The Platform Engineering team wants GitHub as the first provider; later, other teams can add GitLab or an internal registry without modifying the core plugin.

**Tasks:**

1. Create a node library package containing ReleaseInfo, ReleaseSource, and ReleaseSourcesExtensionPoint.
2. Create releaseSourcesExtensionPoint using createExtensionPoint with ID release-insights.sources.
3. Export the interfaces and reference from the node package.
4. In the Release Insights plugin, call registerExtensionPoint and store providers in a Map.
5. Check for duplicate IDs before adding a provider.
6. In plugin init, read the registry and build a router/service using the registered providers.
7. Create a backend module with pluginId release-insights and moduleId github-release-source.
8. Declare releaseSourcesExtensionPoint along with rootConfig/logger in the module's deps.
9. Instantiate GitHubReleaseSource and call addSource in module init.
10. Export the module as the package's default export.
11. Install the plugin and module in the same backend instance.
12. Test with no module, one module, and two modules.
13. Test a duplicate provider ID and verify the backend reports a clear error.
14. Document how to version the extension point if the interface needs to change.

Documentation template:

```markdown
# Backend Extension Point Design

Plugin:
- Plugin ID:
- Extension point ID:
- Node library package:

Contract:
- Provider interface:
- Extension point methods:
- Duplicate ID behavior:
- Error behavior:

Module:
- Module ID:
- Target plugin:
- Imported extension point:
- Core services used:
- Provider implementation:

Lifecycle:
- Module init completed:
- Plugin init reads registry:
- Behavior when no module is installed:

Validation:
- Empty registry:
- Single provider:
- Multiple providers:
- Duplicate provider:
- Provider initialization failure:

Compatibility:
- Extension point version:
- Deprecation plan:
- Internal owner:
```

### Self-assessment criteria

- Create the extension point properly using createExtensionPoint.
- Plugin registers the implementation with registerExtensionPoint.
- Module consumes the reference in registerInit's deps.
- Module uses the correct pluginId and moduleId.
- Extension point is exported from the node library package.
- Plugin init only reads the registry after module init completes.
- Duplicate IDs and empty provider lists are handled.
- Understand factory-based extension points and module startup failures.
- Distinguish backend extension points from config, services, and frontend extensions.

## 14. Connecting to DEVOPS_BACKSTAGE Capabilities

Backend extension points allow the developer portal to integrate many systems while preserving clear boundaries of responsibility:

- **Software Catalog:** add entity providers, processors, or validators via modules.
- **Software Templates:** register custom actions to create repositories, configure pipelines, or provision resources.
- **TechDocs:** add readers, publishers, or documentation sources tailored to internal platforms.
- **API Catalog:** add providers or enrichers to synchronize API metadata.
- **CI/CD and cloud integration:** register providers for GitHub, GitLab, Kubernetes, registries, and deployment platforms.
- **Identity and Permission:** extend policies or resource integrations via mechanisms exposed by plugins.
- **Platform governance:** separate core plugins from per-team and per-system integration modules.

The plugin publishes a small contract, modules implement the extensions, and the backend manages initialization order. This model enables DEVOPS_BACKSTAGE to support many integration environments while keeping dependencies, versioning, and maintenance ownership under control.

## References

Official Backstage documentation:

- [Backend Plugin Extension Points](https://backstage.io/docs/backend-system/architecture/extension-points/): definition, registration, factory-based extension points, and design principles.
- [Plugin Modules](https://backstage.io/docs/backend-system/architecture/modules/): module lifecycle, relationship with plugins, and init ordering.
- [Building Backend Plugins and Modules](https://backstage.io/docs/backend-system/building-plugins-and-modules/): creating backend plugins/modules and extension point integration examples.
- [Backend Plugin Registration API](https://backstage.io/api/next/interfaces/_backstage_backend-plugin-api.index.BackendPluginRegistrationPoints.html): registerExtensionPoint and registerInit.
- [createExtensionPoint API](https://backstage.io/api/stable/functions/_backstage_backend-plugin-api.index.createExtensionPoint.html): creating an extension point reference.
- [Frontend Extensions](https://backstage.io/docs/frontend-system/architecture/extensions/): the Frontend System's own extension mechanism to distinguish from backend extension points.
