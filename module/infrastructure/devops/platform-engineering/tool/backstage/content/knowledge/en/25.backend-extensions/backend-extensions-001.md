# Distinguishing Backend Plugin, Backend Module, and Service Factory

## 1. Objectives and Context

The Backstage Backend System is built on a modular architecture. A backend instance can install multiple plugins, modules, and service factories. These three components all participate in the startup process, yet serve distinct responsibilities:

- **Backend plugin** provides primary backend functionality, such as Software Catalog, Scaffolder, or an organization's internal API.
- **Backend module** extends or customizes an existing plugin through an extension point exposed by that plugin.
- **Service factory** creates an implementation for a service interface and registers that implementation into the backend's dependency injection container.

Choosing the wrong component can make the architecture difficult to maintain. For example, creating a new plugin just to add a Catalog processor introduces an unnecessary plugin boundary. Conversely, using a module to implement an independent domain API tightly couples that functionality to another plugin. Using a service factory to register a new HTTP route also confuses shared dependencies with business capabilities.

This lesson belongs to the **Backend Extensions** chapter of the DEVOPS_BACKSTAGE module, focusing on how to distinguish the three components and how they collaborate in the new Backend System. After this lesson, you will be able to:

1. Describe the roles of a backend instance, plugin, module, service, and service factory.
2. Determine when to create a new plugin and when to extend a plugin with a module.
3. Design a service interface and `ServiceRef` for replaceable dependencies.
4. Write the skeleton for `createBackendPlugin`, `createBackendModule`, and `createServiceFactory`.
5. Register features into a backend instance and understand initialization order.
6. Avoid common mistakes regarding extension points, dependency graphs, scopes, and plugin isolation.

## 2. Overview of the Backend System

### 2.1. Backend instance as the assembly point

A backend instance is the unit of backend initialization and deployment. It does not inherently contain the business logic of Catalog or Scaffolder; its primary responsibility is to assemble installed features, provide core services, and manage the startup lifecycle.

Minimal example:

```ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-catalog-backend'));
backend.add(import('@backstage/plugin-scaffolder-backend'));

backend.start();
```

`createBackend()` creates a backend instance with default implementations for core services. `backend.add()` registers features to run within that instance. `backend.start()` begins the initialization process and validates dependencies/conflicts.

A single backend instance can contain multiple plugins and modules. An organization can also split into multiple backend deployments to scale or isolate features. The deployment boundary lies at the backend instance; installing an additional plugin does not automatically require creating a new deployment.

### 2.2. Three components at different layers

```mermaid
flowchart TD
    B["Backend instance / DI container"]
    B --> P["Backend plugin"]
    B --> M["Backend module"]
    B --> F["Service factory"]
    M -->|"Extends plugin via extension point"| P
    F -->|"Provides implementation for ServiceRef"| P
    F -->|"Provides implementation for ServiceRef"| M
    P -->|"Registers init, routes, processors, or features"| X["Backend runtime"]
```

The diagram illustrates conceptual relationships. A service factory can provide a service to a plugin or module; a module is attached to a target plugin and uses its extension points/services. The backend instance resolves dependencies and coordinates startup.

### 2.3. Quick comparison table

| Component | Responsibility | Creation API | How it connects |
| --- | --- | --- | --- |
| Backend plugin | Provides primary backend functionality | `createBackendPlugin` | Registered into a backend instance |
| Backend module | Adds behavior to a target plugin | `createBackendModule` | Uses the plugin's extension point in the same backend instance |
| Service factory | Provides implementation for a service interface | `createServiceFactory` | Registers a provider for a `ServiceRef` in a backend instance |

A plugin creates a capability. A module alters or augments a capability inside a plugin. A service factory supplies dependencies for plugins/modules to use.

## 3. Backend Plugin

### 3.1. Plugins provide independent functionality

A backend plugin is the unit that delivers primary backend functionality. For example:

- `catalog`: stores, queries, and processes Software Catalog entities.
- `scaffolder`: executes Software Template tasks and custom actions.
- `search`: provides search capabilities.
- Internal plugins such as `release-insights`: provide APIs and workflows for reading release information.

A plugin has a unique `pluginId` and a `register` callback. The plugin declares service dependencies, the extension points it exposes, and initialization steps via `env.registerInit`.

Under the Backend System's isolation principle, a plugin does not directly call internal code of another plugin for business communication. If two plugins need to exchange business data, they should use APIs over the network. Shared services like logger, config, or database abstraction are infrastructure dependencies provided by the Backend System.

### 3.2. Creating a plugin with createBackendPlugin

Example of a `release-insights` plugin using the logger core service on startup:

```ts
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';

export const releaseInsightsPlugin = createBackendPlugin({
  pluginId: 'release-insights',

  register(env) {
    env.registerInit({
      deps: {
        logger: coreServices.logger,
      },
      async init({ logger }) {
        logger.info('Release Insights backend initialized');
      },
    });
  },
});
```

The plugin is exported from its backend package and can be installed into a backend instance:

```ts
import { createBackend } from '@backstage/backend-defaults';
import releaseInsightsPlugin from '@internal/plugin-release-insights-backend';

const backend = createBackend();
backend.add(releaseInsightsPlugin);
backend.start();
```

In a real-world example, a plugin might additionally depend on `coreServices.httpRouter`, `coreServices.database`, `coreServices.rootConfig`, `coreServices.scheduler`, or services provided by other packages. Only declare dependencies that the plugin actually uses.

### 3.3. Plugins registering extension points

A plugin can expose extension points so modules can add functionality. For instance, Scaffolder can expose an extension point for modules to register custom actions. Catalog exposes an extension point for processing extensions.

An extension point is an API that a plugin intentionally opens to allow customization. The plugin decides which interfaces are supported and when registered extensions are used.

A plugin can expose multiple extension points. It is best to design small interfaces with clear responsibilities that can be maintained across multiple versions.

### 3.4. Configuration or extension point?

Prefer static configuration when only values such as URLs, timeouts, environment names, or feature flags need to change. Use an extension point when injecting new implementations or logic, such as adding a processor, provider, action, or policy evaluator.

There is no need to create a module merely to change a configuration value already supported by the plugin.

### 3.5. Plugins must follow isolation and scalability

- Do not store business state solely in memory if the plugin may run across multiple replicas.
- Persist state in a database or external service.
- Do not directly import internal implementations of another plugin for business calls.
- If other plugins need to integrate, publish an API client/contract in a node library package and communicate over the appropriate runtime API.
- Do not assume a plugin always runs in the same process as another plugin; the architecture allows splitting them into separate backend deployments.

## 4. Backend Module

### 4.1. A module extends a target plugin

A backend module adds features or modifies the behavior of an existing plugin. A module:

- Has a `pluginId` identifying the plugin it extends.
- Has a unique `moduleId` within the scope of that plugin.
- Uses extension points exposed by the target plugin.
- Can depend on services of the target plugin and core services.
- Must be installed in the same backend instance as the target plugin.

A module does not establish an independent plugin boundary. It is an extension installed alongside the plugin it targets.

When a module depends on a plugin-scoped service of the target plugin, the module receives the exact same service instance that the target plugin will receive later. A module does not have its own set of plugin-scoped services; this is part of the plugin extension relationship.

Examples:

- Adding a Catalog processor to read internal annotations.
- Adding a Catalog entity provider for a CMDB system.
- Adding a Scaffolder action to create repositories according to organizational standards.
- Adding an auth provider or integration handler to a plugin with the corresponding extension point.

### 4.2. Creating a module with createBackendModule

Example of a module adding a processor to Software Catalog:

```ts
import {
  coreServices,
  createBackendModule,
} from '@backstage/backend-plugin-api';
import { catalogProcessingExtensionPoint } from '@backstage/plugin-catalog-node';
import { MyCustomProcessor } from './MyCustomProcessor';

export const catalogCustomProcessorModule = createBackendModule({
  pluginId: 'catalog',
  moduleId: 'custom-processor',

  register(env) {
    env.registerInit({
      deps: {
        catalog: catalogProcessingExtensionPoint,
        logger: coreServices.logger,
      },
      async init({ catalog, logger }) {
        catalog.addProcessor(new MyCustomProcessor(logger));
      },
    });
  },
});
```

`catalogProcessingExtensionPoint` is imported from the `@backstage/plugin-catalog-node` package, which is the library package exposing the extension point. The module does not need to directly import the implementation package `@backstage/plugin-catalog-backend`.

In the example, `MyCustomProcessor` is an organization-authored class and must implement the Catalog processor interface corresponding to the Backstage version in use. The module receives the extension point and logger in `deps`, then registers the processor inside `init`.

### 4.3. Installing a module alongside its target plugin

Register both the Catalog plugin and the module into the same backend instance:

```ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-catalog-backend'));
backend.add(import('@internal/plugin-catalog-backend-module-custom-processor'));

backend.start();
```

A module cannot extend Catalog if the Catalog plugin is not installed in that backend instance. If Catalog is deployed in another backend instance, the module must be installed in the instance running Catalog.

### 4.4. Initialization order

Modules extending a plugin are initialized before that plugin. The backend waits for the modules' `init` callbacks to complete so the plugin can use all registered extensions.

This has two consequences:

1. A module must register with the extension point during its `init`.
2. Once the module's `init` has completed, the module cannot continue adding extensions to the plugin in an arbitrary deferred manner.

```mermaid
sequenceDiagram
    participant B as Backend instance
    participant M as Backend module
    participant P as Target plugin
    B->>M: Resolve dependencies and init
    M->>P: Register extension via ExtensionPoint
    M-->>B: Init completed
    B->>P: Init plugin
    P->>P: Use registered extensions
```

### 4.5. A module can extend multiple extension points

A module can depend on multiple extension points of the same target plugin. For example, a Catalog module can register both a processor and an entity provider if those two parts serve the same integration.

However, you should split into separate modules/packages when capabilities are unrelated or need independent installation. Each module package should typically export a single module instance; that module can extend multiple related extension points.

### 4.6. Extension points are public APIs

An extension point is a contract between a plugin and a module. The plugin should design small interfaces with clear names and consider compatibility:

- Expose only the hooks that are genuinely needed.
- Use interface/options objects so parameters can be extended.
- Avoid requiring modules to depend on private implementations.
- When a breaking change is necessary, consider creating a new extension point version and deprecating the old version.
- Document execution order explicitly if multiple modules register extensions.

A module can only use extension points exposed by the target plugin. If a plugin lacks an appropriate extension point, do not force the module to access plugin internals; propose an extension API or reconsider the boundary design.

## 5. Service and Service Factory

### 5.1. Services are injected interfaces

Backend services provide shared functionality to plugins and modules. A service is described by a TypeScript interface and a `ServiceRef` used to declare dependencies.

Example of a service providing release metadata lookup capabilities:

```ts
import { createServiceRef } from '@backstage/backend-plugin-api';

export interface ReleaseMetadataService {
  getLatestRelease(
    serviceName: string,
  ): Promise<{ version: string } | undefined>;
}

export const releaseMetadataServiceRef =
  createServiceRef<ReleaseMetadataService>({
    id: 'release-insights.release-metadata',
  });
```

A `ServiceRef` is an identifier for the interface; it is not the implementation. A plugin/module declares a dependency using this reference, and the Backend System finds the appropriate service factory to instantiate it.

A service ID must be unique within the backend, typically following the `<pluginId>.<serviceName>` convention.

### 5.2. createServiceFactory provides the implementation

A service factory defines:

- `service`: the service reference that the factory implements.
- `deps`: other services needed to construct the implementation.
- `factory`: a function that receives the resolved dependencies and returns an object implementing the interface.

Example default implementation:

```ts
import {
  coreServices,
  createServiceFactory,
} from '@backstage/backend-plugin-api';
import { releaseMetadataServiceRef } from './ReleaseMetadataService';

export const releaseMetadataServiceFactory = createServiceFactory({
  service: releaseMetadataServiceRef,
  deps: {
    logger: coreServices.logger,
  },
  factory({ logger }) {
    return {
      async getLatestRelease(serviceName) {
        logger.info('Looking up latest release for ' + serviceName);

        // Replace with an actual repository/API client.
        return undefined;
      },
    };
  },
});
```

A factory can also be async if it needs to initialize a connection or read resources before returning the implementation. Do not create circular dependencies between service factories; the Backend System detects dependency cycles and refuses to start the backend.

### 5.3. Plugins use services via ServiceRef

A plugin does not need to know which class or package implements the service. It only declares the interface reference:

```ts
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';
import { releaseMetadataServiceRef } from './ReleaseMetadataService';

export const releaseInsightsPlugin = createBackendPlugin({
  pluginId: 'release-insights',

  register(env) {
    env.registerInit({
      deps: {
        logger: coreServices.logger,
        releaseMetadata: releaseMetadataServiceRef,
      },
      async init({ logger, releaseMetadata }) {
        const release = await releaseMetadata.getLatestRelease('payment-api');

        logger.info(
          release
            ? 'Latest payment-api release: ' + release.version
            : 'No payment-api release found',
        );
      },
    });
  },
});
```

The backend instance registers the factory and the plugin:

```ts
import { createBackend } from '@backstage/backend-defaults';
import { releaseMetadataServiceFactory } from './releaseMetadataServiceFactory';
import { releaseInsightsPlugin } from './plugin';

const backend = createBackend();

backend.add(releaseMetadataServiceFactory);
backend.add(releaseInsightsPlugin);

backend.start();
```

When initializing the plugin, the backend resolves `releaseMetadataServiceRef` using the registered factory and injects the implementation into the `init` callback.

### 5.4. Service scopes: plugin and root

Service references have two scopes:

| Scope | Instance lifecycle | When appropriate |
| --- | --- | --- |
| `plugin` | One instance per plugin using the service; modules extending a plugin receive the target plugin's instance | Default choice; needs per-plugin context or state isolation |
| `root` | One shared instance across a backend instance | Truly backend-level infrastructure capabilities independent of plugin context |

Plugin scope is the default. It allows a service to use plugin metadata and a logger tagged with the corresponding plugin.

A root-scoped service may only depend on other root-scoped services. It is always initialized even if no plugin requests it. Because of those constraints, root scope is less common; use it only when a backend-wide implementation is genuinely needed.

Do not choose root scope merely to share mutable business state between plugins. Plugins that need to exchange business data should preserve API/network boundaries in accordance with the plugin isolation architecture.

### 5.5. Default service factory

A service reference can declare a `defaultFactory`. When the backend does not register an explicit factory for that service, the default factory supplies the default implementation.

This is useful when a package exports a service used by other plugins and wants consumers to be able to use the service without manually wiring a factory in the backend.

Condensed example:

```ts
import {
  coreServices,
  createServiceFactory,
  createServiceRef,
} from '@backstage/backend-plugin-api';

export interface FeatureFlagService {
  isEnabled(flag: string): Promise<boolean>;
}

export const featureFlagServiceRef = createServiceRef<FeatureFlagService>({
  id: 'release-insights.feature-flags',
  defaultFactory: async service =>
    createServiceFactory({
      service,
      deps: { logger: coreServices.logger },
      factory({ logger }) {
        return {
          async isEnabled(flag) {
            logger.debug('Using default feature flag implementation: ' + flag);
            return false;
          },
        };
      },
    }),
});
```

However, only provide a default factory if the implementation is safe when instantiated across different dependency graphs/package versions. If a service requires a single unique instance or has a shared root context sensitive to duplicate package installations, requiring the integrator to register the factory explicitly is safer.

### 5.6. Overriding an implementation

A service factory is the customization point for implementations. A backend should only have one selected factory per service in a backend instance. If you want to replace the default implementation with a custom one:

1. Keep the interface and `ServiceRef` unchanged.
2. Create a new factory implementing the same interface.
3. Ensure the backend registers the single intended provider for that reference.
4. Verify compatible dependencies and scope.
5. Test the consumer plugin with the replacement implementation.

Do not register two competing factories for the same service and expect the backend to pick one based on registration order.

## 6. How the Three Components Work Together

### 6.1. Example: adding a Catalog processor

Suppose an organization needs to read the `acme.example.com/team-tier` annotation and attach that information to Catalog entities.

- The Catalog backend plugin provides Catalog functionality and `catalogProcessingExtensionPoint`.
- A custom Catalog module registers `MyCustomProcessor` via the extension point.
- The module can use `coreServices.logger` or a custom service via `ServiceRef`.
- A service factory supplies the implementation for the service that the processor/module needs.

In this case, a module is the right choice because the feature only extends Catalog's processing pipeline. There is no need to create a new backend plugin just to add a processor.

### 6.2. Example: building a standalone Release Insights system

If an organization needs its own API to query releases, store promotion history, expose endpoints, and maintain a separate lifecycle/deployment, create a `release-insights` backend plugin.

This plugin can:

- Register a router and API endpoints.
- Use database/core services.
- Expose a service interface if a shared capability is needed.
- Expose an extension point if other modules should contribute providers.

If another package needs to alter internal behavior inside `release-insights`, a module targeting this plugin can be created, provided the plugin exposes an appropriate extension point.

### 6.3. Example: swapping how the release database is accessed

If a plugin needs a `ReleaseMetadataService` abstraction where each environment uses a different implementation, use a service interface and service factory:

- Local development can use an in-memory/mock implementation.
- Production can use a database-backed implementation.
- Integration tests can use a fake implementation.

The consumer plugin keeps the same code because it only depends on `releaseMetadataServiceRef`.

## 7. Selection Rules

### 7.1. Decision tree

```mermaid
flowchart TD
    A["Need to add backend functionality?"] --> B{"Is this an independent capability with its own API/lifecycle?"}
    B -->|Yes| P["Create a backend plugin"]
    B -->|No| C{"Need to swap the implementation of a service interface?"}
    C -->|Yes| F["Create a service factory"]
    C -->|No| D{"Does the target plugin have a suitable extension point?"}
    D -->|Yes| M["Create a backend module"]
    D -->|No| E["Propose an extension point or redesign the plugin"]
```

If you only need to change a URL, timeout, or configuration value already supported by the plugin, use static configuration before creating a new module/service.

### 7.2. Scenario matrix

| Need | Choice | Reason |
| --- | --- | --- |
| Create a new business API for release history | Backend plugin | Capability has its own endpoints, data model, and lifecycle |
| Add a processor to Catalog | Backend module | Extends Catalog through an extension point |
| Add a custom action to Scaffolder | Backend module | Scaffolder exposes an extension point for actions |
| Replace a service interface implementation | Service factory | Provides an implementation for a `ServiceRef` |
| Change a plugin's timeout/URL | Static configuration | Only modifies configuration parameters |
| Install plugins and modules into a deployment | Backend instance | The backend instance assembles and starts features |

### 7.3. Confusions to avoid

- **A module is not a sub-plugin:** a module does not create an independent API boundary and must run alongside its target plugin.
- **A service factory is not a service:** the factory creates the implementation; the service is the injected interface/instance.
- **A ServiceRef does not create an implementation on its own:** a registered factory or default factory is required.
- **An extension point is not a service factory:** an extension point is provided by a plugin for modules to register extensions; a service factory provides an implementation for a service reference.
- **A backend instance is not a plugin:** it assembles and coordinates features.
- **Adding a package does not mean adding a deployment:** multiple features can run inside one backend instance.

## 8. Package Structure and Naming

Common packages:

| Package | Role |
| --- | --- |
| `plugin-<pluginId>-backend` | Backend plugin implementation |
| `plugin-<pluginId>-node` | Extension points, types, and utilities needed by modules/consumers |
| `plugin-<pluginId>-backend-module-<moduleId>` | Module extending a plugin |
| `packages/backend` | Backend instance assembling features |

Naming conventions:

- `pluginId` is the stable identifier of the plugin and usually matches the package name after stripping `-backend`.
- `moduleId` identifies the module within its target plugin.
- Service IDs must be globally unique, typically formatted as `<pluginId>.<serviceName>`.
- Extension point IDs should describe the capability, such as `catalog.processing`.

A module should depend on the node/library package that exposes the extension point rather than directly importing the backend plugin package. This reduces the risk of duplicate plugin packages and preserves the public API boundary.

## 9. Testing and Troubleshooting

### 9.1. Testing a plugin

- Verify the plugin registers the correct `pluginId`.
- Check that dependencies are injected into `init`.
- Verify routes or API endpoints work as expected.
- Mock core services or custom services using backend test utilities.
- Verify the plugin does not keep mutable state in memory if running across multiple replicas.

### 9.2. Testing a module

- Install the module alongside the target plugin in a test backend.
- Verify the extension is registered before plugin init.
- Check that the processor/provider/action is received and used by the plugin.
- Check behavior when the target plugin is not installed.
- Check errors when an extension is registered twice or a module lacks dependencies.

### 9.3. Testing a service factory

- Verify the factory implements the service interface properly.
- Check that every dependency in `deps` has a provider.
- Verify plugin-scoped services are created with the expected scope.
- Test replacing the factory with a fake/mock implementation.
- Check for dependency cycles and provider conflicts.

### 9.4. Troubleshooting

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| Backend fails to start due to missing service | Plugin/module depends on a `ServiceRef` with no factory | Register a factory or declare a `defaultFactory` |
| Backend reports circular dependency | Two service factories depend on each other | Split interfaces or invert the dependency |
| Module has no effect | Module was not added or has the wrong `pluginId` | Install the module in the same backend instance as the target plugin |
| Extension is not picked up by plugin | Module uses the wrong extension point or registers after init | Check the public extension point and register inside module init |
| Importing module pulls in backend plugin package | Module depends on the wrong package | Import the extension point from the plugin's node package |
| Duplicate module ID or plugin ID | Naming/registration conflict | Ensure IDs are unique within their respective scopes |
| Service factory conflict | Multiple providers implement the same service | Register only the single intended factory for the `ServiceRef` |
| Root service cannot access plugin service | Root scope can only depend on root scope | Move the service to plugin scope or split dependencies |
| Plugin works on single instance but fails when scaled | Mutable state resides in memory | Move state to a database or external service |

## 10. Hands-on Exercise

An organization uses Backstage with Catalog and Scaffolder. They need to:

- Add a processor to Catalog to read internal metadata.
- Add an action to Scaffolder to create change requests.
- Build a `release-insights` API to query release history.
- Allow the `release-insights` plugin to use a release-metadata-reading abstraction whose implementation can be swapped between staging and production.

Perform the following:

1. Choose the appropriate component for each requirement and explain why.
2. Write the `createBackendModule` skeleton for the Catalog processor.
3. Describe the extension point used by the Scaffolder module.
4. Write the `createBackendPlugin` skeleton for `release-insights`.
5. Declare `ReleaseMetadataService` and `releaseMetadataServiceRef`.
6. Write `createServiceFactory` for the default implementation.
7. Register the plugin, module, and service factory into a backend instance.
8. Draw the dependency graph and explain the init order.
9. Propose tests for missing provider, duplicate factory, extension point, and plugin isolation.

**Completion criteria:** accurately distinguish independent capabilities, plugin extensions, and dependency implementations; install the module alongside the target plugin; service factory implements the `ServiceRef` correctly; backend startup resolves the dependency graph; no circular dependencies or plugin isolation violations.

## Official References

- [Backstage – Backend System Overview](https://backstage.io/docs/backend-system/)
- [Backstage – Backend Instances](https://backstage.io/docs/backend-system/architecture/backends/)
- [Backstage – Backend Plugins](https://backstage.io/docs/backend-system/architecture/plugins/)
- [Backstage – Plugin Modules](https://backstage.io/docs/backend-system/architecture/modules/)
- [Backstage – Backend Plugin Extension Points](https://backstage.io/docs/backend-system/architecture/extension-points/)
- [Backstage – Backend Services and Service Factories](https://backstage.io/docs/backend-system/architecture/services/)
- [Backstage – Building Backend Plugins and Modules](https://backstage.io/docs/backend-system/building-plugins-and-modules/)
