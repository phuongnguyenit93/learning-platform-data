# Choosing Built-in Core Services or Custom Services Based on Need

> **Chapter: Backend Extensions.** In **DEVOPS_BACKSTAGE**, backend plugins need foundational capabilities such as logging, configuration, databases, authentication, HTTP routing, and task scheduling. Backstage provides core services so plugins can share these capabilities. When business logic requires a custom contract, you can create a custom service and register its implementation via dependency injection. This lesson guides choosing the right extension level, distinguishing custom services from plugin/module extension points, and designing services that are testable, replaceable, and safe to operate.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Identify core services and select the service that fits your requirement.
2. Distinguish core services, custom services, plugins, modules, and extension points.
3. Know when static configuration or an internal helper class is sufficient.
4. Declare a service contract using a TypeScript interface.
5. Create a ServiceRef with createServiceRef and an implementation with createServiceFactory.
6. Inject services into a backend plugin via deps and init.
7. Choose plugin scope or root scope appropriate to lifecycle and usage boundaries.
8. Override a core service when backend-wide behavior must change.
9. Use extension points and backend modules to extend a specific plugin.
10. Maintain boundaries between plugins and avoid direct dependencies on internal implementations.
11. Test plugins and services using @backstage/backend-test-utils.
12. Manage configuration, credentials, errors, startup, and service upgrades.

## 2. What Is a Backend Service?

A backend service is a contract requested by a plugin or module to use a capability. The contract defines the methods consumers may call; the actual implementation is supplied by the backend at startup.

The backend system uses dependency injection. Each backend instance acts as a container managing service references, service factories, and the dependencies among them.

### 2.1 Three parts of a service

| Component | Role | Example |
|---|---|---|
| Service interface | Defines the behavior consumers can call | `DeploymentService.getByEntity()` |
| Service reference | Identifies the contract to declare a dependency | `deploymentServiceRef` |
| Service factory | Creates the implementation and injects dependencies | `deploymentServiceFactory` |

A plugin declares dependencies via service references. When the backend starts, the framework locates the corresponding factory, initializes its dependencies first, and passes the implementation into init.

```mermaid
flowchart TD
  APP["Backend instance / DI container"] --> FACTORY["Service factory"]
  FACTORY --> IMPL["Service implementation"]
  REF["ServiceRef + interface"] --> PLUGIN["Backend plugin"]
  IMPL --> PLUGIN
  CORE["Core services"] --> FACTORY
  CONFIG["Configuration"] --> FACTORY
  PLUGIN --> ROUTE["HTTP route / job / business operation"]
```

### 2.2 Not every class ending in Service needs to be a ServiceRef

An internal class may be named with a Service suffix per application naming habits, yet not necessarily belong in Backstage dependency injection.

Create a ServiceRef only when there is a clear need for a contract and pluggable implementation, such as:

- Multiple components need to depend on the same business API.
- You want to swap implementations without modifying consumers.
- You want to inject dependencies that can be mocked in tests.
- You want integrators to install custom factories or override implementations.
- You want a clean boundary between a public interface and concrete implementations.

If a class only serves one route or one plugin and does not need to be swapped, keep it as an internal class and pass dependencies via its regular constructor.

## 3. Built-in Core Services in Backstage

Core services supply shared capabilities to backend plugins and modules. In a backend created with createBackend from @backstage/backend-defaults, the essential core services are registered by default. Their references are exported under the coreServices namespace from @backstage/backend-plugin-api.

Example import:

```ts
import { coreServices } from '@backstage/backend-plugin-api';
```

### 3.1 Configuration, logging, and operations group

| Core service | Role | When to use |
|---|---|---|
| `rootConfig` | Access static backend configuration | Reading provider URLs, timeouts, feature settings |
| `logger` | Plugin-contextualized logger | Logging from routes, services, and workers |
| `rootLogger` | Backend-level logger | Infrastructure running at root scope |
| `lifecycle` | Plugin startup/shutdown hooks | Closing clients, flushing buffers, cleaning resources |
| `rootLifecycle` | Backend-level lifecycle hooks | Startup or shutdown tasks at root scope |
| `rootHealth` | Health endpoints for the backend | Reporting overall backend health status |
| `pluginMetadata` | Metadata of the current plugin | Attaching plugin ID to logic or telemetry |
| `rootInstanceMetadata` | Metadata of the backend instance | Distinguishing instances in multi-backend deployments |

`logger` is usually the right choice for plugins because it attaches plugin context to logs. Use `rootLogger` only when a root-scoped service needs a logger in the same scope.

### 3.2 Data and background tasks group

| Core service | Role | When to use |
|---|---|---|
| `database` | Access database via Backstage abstraction | Storing plugin data, running queries and migrations |
| `cache` | Key-value cache | Caching provider responses or computed results |
| `scheduler` | Distributed background task scheduling | Syncing Catalog, refreshing statuses, polling providers |

Use `database` to obtain a Backstage-managed database client rather than opening separate connection pools per plugin. Use `cache` for reproducible data with appropriate TTLs. For periodic background work, prefer scheduler over creating raw `setInterval` timers inside plugins.

### 3.3 HTTP, authentication, and identity group

| Core service | Role | When to use |
|---|---|---|
| `httpRouter` | Register plugin HTTP routes | Building a plugin's REST API |
| `rootHttpRouter` | Register routes for root-scoped services | Backend-wide endpoints not tied to a single plugin |
| `httpAuth` | Authenticate credentials from HTTP requests | Extracting trusted principals and credentials |
| `auth` | Authentication and token credentials | Issuing/verifying tokens via Backstage auth flows |
| `userInfo` | Fetch authenticated user info | Reading user entity ref and identity metadata |
| `discovery` | Resolve base URLs of other backend plugins | Calling another plugin's API over the network |

Never manually parse JWTs or trust identity fields supplied in a request body. Use `httpAuth`, `auth`, and `userInfo` for their intended use cases. When calling another backend plugin, use `discovery` to look up the endpoint instead of hardcoding URLs.

### 3.4 Authorization and resource access group

| Core service | Role | When to use |
|---|---|---|
| `permissions` | Integrate with the Permission Framework | Checking caller permissions |
| `permissionsRegistry` | Register permissions, resource types, and rules | Exposing permissions supported by a plugin |
| `auditor` | Record audit events | Tracking sensitive actions or state changes |

If a plugin exposes APIs with side effects, use the permission framework to check authorization before executing actions. The auditor service is suited for recording actors, operations, and outcomes without logging secrets.

### 3.5 Content integration and other services group

| Core service | Role | When to use |
|---|---|---|
| `urlReader` | Read external content via integrations | Reading files or metadata from SCM/source locations |
| `tokenManager` | Legacy service token authentication | Do not choose for new designs; use `auth` |
| `identity` | Legacy user authentication API | Do not choose for new designs; use `auth` and `userInfo` |

Current Core Services documentation marks `identity` and `tokenManager` as deprecated. Use the Auth Service for authentication and credential management following current guidance.

### 3.6 APIs currently marked alpha

Some core services are marked Alpha in current documentation, such as:

- `metrics`: plugin-scoped metrics instrumentation.
- `tracing`: plugin-scoped trace span emission.
- `actions` and `actionsRegistry`: action registry/runtime APIs.

Use these APIs only when you accept the potential churn of alpha APIs. Check documentation and installed package versions before adopting them into long-lived internal contracts.

## 4. Decision Flow: Core Service or Custom Service?

Start by classifying what the requirement actually needs.

### 4.1 Selection matrix

| Requirement | Option to consider first | Example |
|---|---|---|
| Logging, config, database, cache, scheduler, auth | Core service | Using `coreServices.logger` or `coreServices.database` |
| Only changing URLs, timeouts, or feature settings | Static configuration | `app-config.yaml` |
| Adding providers/actions/processors to an existing plugin | Extension point + backend module | Adding a Catalog entity provider |
| Custom business domain needing an injectable, swappable interface | Custom service | `DeploymentService` |
| Independent API for consumers or separate deployment boundary | Backend plugin | A deployment management plugin |
| Small helper logic used within a single route | Internal class/helper | Status formatting helper |

### 4.2 Decision tree

```mermaid
flowchart TD
  START["New backend requirement"] --> CORE{"Already covered by a core service?"}
  CORE -->|"Yes"| USECORE["Inject coreServices"]
  CORE -->|"Only config values change"| CONFIG["Use static configuration"]
  CORE -->|"No"| EXIST{"Extending an existing plugin?"}
  EXIST -->|"Yes"| EXT{"Does the plugin have an extension point?"}
  EXT -->|"Yes"| MODULE["Create a backend module"]
  EXT -->|"No"| CUSTOMIZE["Propose extension point API or custom plugin"]
  EXIST -->|"No"| SHARED{"Need an injectable/swappable business contract?"}
  SHARED -->|"Yes"| SERVICE["Create ServiceRef + ServiceFactory"]
  SHARED -->|"No"| LOCAL["Use internal class/helper"]
  SERVICE --> API{"Need an independent API or separate boundary?"}
  API -->|"Yes"| PLUGIN["Create backend plugin and communicate via HTTP"]
  API -->|"No"| DONE["Use service inside the plugin"]
```

### 4.3 Questions to answer before writing code

- Does this capability already exist in `coreServices`?
- Is this configuration, a plugin behavioral extension, or a new business capability?
- Is the consumer a single route inside one plugin, a module, or multiple plugins?
- Does the implementation need to vary by environment or organization?
- Does the service require its own state or database?
- Do consumers in other backends need an API contract to call?
- Does it need independent scaling, deployment, or authorization?
- Who owns the interface, versioning, and failure support?

The answers determine whether to use a core service, config, extension point, custom service, internal helper, or backend plugin.

## 5. When to Use a Core Service

Use a core service whenever the requirement matches a platform capability already provided by Backstage.

Examples in DEVOPS_BACKSTAGE:

- Catalog plugin reads provider config using `rootConfig`.
- Backend routes write logs using `logger`.
- Deployment plugin uses `database` to persist deployment metadata.
- CI plugin uses `cache` to cache build query results.
- Status sync worker uses `scheduler`.
- Routes authenticating users use `httpAuth`.
- Policy enforcement uses `permissions`.
- Plugins reading source files use `urlReader`.
- Plugins calling another backend API use `discovery`.

### 5.1 Injecting core services in a backend plugin

Example plugin needing only logger and configuration:

```ts
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';

export const deploymentPlugin = createBackendPlugin({
  pluginId: 'deployment',
  register(env) {
    env.registerInit({
      deps: {
        logger: coreServices.logger,
        config: coreServices.rootConfig,
      },
      async init({ logger, config }) {
        const providerUrl = config.getString('deployment.baseUrl');

        logger.info('Deployment plugin initialized', {
          providerUrl,
        });
      },
    });
  },
});
```

This illustrates dependency injection. In production, log only non-sensitive configuration details; never log tokens or secrets.

### 5.2 Using core services at the right scope

Some services come in plugin/root scope pairs:

- `logger` is plugin-scoped, while `rootLogger` is root-scoped.
- `lifecycle` is plugin-scoped, while `rootLifecycle` is root-scoped.

Prefer plugin-scoped services for plugin code. Root-scoped services are meant for truly backend-wide functionality initialized once without plugin context.

### 5.3 Avoid rebuilding built-in framework capabilities

Common anti-patterns:

- Creating a custom logger with another logging library when the plugin only needs `logger`.
- Spawning timers in every replica for periodic jobs instead of using `scheduler`.
- Opening a custom database pool instead of using `database`.
- Hardcoding URLs for other plugins instead of using `discovery`.
- Manually parsing token headers instead of using `httpAuth` and `auth`.
- Building an in-memory cache per instance instead of using `cache`.

These shortcuts duplicate functionality, complicate testing, or introduce inconsistencies across backend replicas.

## 6. When Static Configuration Is Enough

If integrators only need to change values or toggle built-in plugin behavior, static configuration is usually the simplest option.

Example:

```yaml
deployment:
  baseUrl: https://deploy.internal.example
  requestTimeoutMs: 5000
  enabled: true
```

The plugin reads configuration via `coreServices.rootConfig`:

```ts
const baseUrl = config.getString('deployment.baseUrl');
const timeoutMs = config.getNumber('deployment.requestTimeoutMs');
const enabled = config.getOptionalBoolean('deployment.enabled') ?? false;
```

Key names and types must match the plugin's config schema. If configuration holds credentials, use Backstage's secret/environment substitution conventions and keep secret values out of frontend configuration.

Use configuration when values change. When new logic, new providers, or custom algorithms are needed, look at extension points or custom services.

## 7. When to Create a Custom Service

Create a custom service when a dedicated business contract needs to be injected, swapped across implementations, or reused in multiple backend components.

For example, `DeploymentService` can:

- Normalize deployment statuses across multiple providers.
- Fetch deployments by entity ref.
- Trigger deployments for permitted environments.
- Abstract API differences between Argo CD and an internal deployment provider.
- Supply fake implementations in tests.

Do not create a custom service merely to wrap a few lines of logic for a single route. It adds value when the contract is more stable than its implementations and has real consumers.

### 7.1 Designing the service interface

Example package `plugins/deployment-node/src/types.ts`:

```ts
export type DeploymentEnvironment = 'development' | 'staging' | 'production';

export interface DeploymentSummary {
  id: string;
  entityRef: string;
  environment: DeploymentEnvironment;
  status: 'pending' | 'running' | 'succeeded' | 'failed';
  updatedAt: string;
}

export interface DeploymentService {
  getByEntity(options: {
    entityRef: string;
    environment?: DeploymentEnvironment;
  }): Promise<DeploymentSummary[]>;

  trigger(options: {
    entityRef: string;
    environment: DeploymentEnvironment;
    requestedBy: string;
  }): Promise<{ operationId: string }>;
}
```

The interface should be concise, capturing the business operations consumers need without leaking HTTP clients, database tables, or provider-specific types.

Async methods accepting options objects make parameters easy to extend and return clearly typed result objects.

### 7.2 Creating the service reference

Create `plugins/deployment-node/src/serviceRef.ts`:

```ts
import { createServiceRef } from '@backstage/backend-plugin-api';
import type { DeploymentService } from './types';

export const deploymentServiceRef = createServiceRef<DeploymentService>({
  id: 'deployment.service',
});
```

Service IDs must be unique within a backend instance. The common convention is `'<pluginId>.<serviceName>'`.

By default, a service ref has `plugin` scope. This means each consumer plugin receives its own implementation instance created by the corresponding factory. Never assume multiple plugins will share one singleton service instance.

### 7.3 Creating the implementation

Example `plugins/deployment-backend/src/service/DefaultDeploymentService.ts`:

```ts
import type {
  DeploymentEnvironment,
  DeploymentService,
  DeploymentSummary,
} from '@internal/plugin-deployment-node';

export interface DeploymentApiClient {
  listByEntity(options: {
    entityRef: string;
    environment?: DeploymentEnvironment;
  }): Promise<DeploymentSummary[]>;

  trigger(options: {
    entityRef: string;
    environment: DeploymentEnvironment;
    requestedBy: string;
  }): Promise<{ operationId: string }>;
}

export class DefaultDeploymentService implements DeploymentService {
  constructor(private readonly client: DeploymentApiClient) {}

  getByEntity(options: {
    entityRef: string;
    environment?: DeploymentEnvironment;
  }) {
    return this.client.listByEntity(options);
  }

  trigger(options: {
    entityRef: string;
    environment: DeploymentEnvironment;
    requestedBy: string;
  }) {
    return this.client.trigger(options);
  }
}
```

`DeploymentApiClient` represents the provider adapter. The service implementation orchestrates business logic and delegates to the adapter; HTTP details, retries, serialization, and authentication stay encapsulated inside the client.

### 7.4 Creating the service factory

The factory is responsible for creating the implementation and injecting required dependencies:

```ts
import {
  coreServices,
  createServiceFactory,
} from '@backstage/backend-plugin-api';

import { deploymentServiceRef } from '@internal/plugin-deployment-node';
import { DefaultDeploymentService } from './DefaultDeploymentService';
import { DeploymentApiClientImpl } from './DeploymentApiClientImpl';

export const deploymentServiceFactory = createServiceFactory({
  service: deploymentServiceRef,
  deps: {
    config: coreServices.rootConfig,
    logger: coreServices.logger,
  },
  factory({ config, logger }) {
    const client = new DeploymentApiClientImpl({
      baseUrl: config.getString('deployment.baseUrl'),
      logger,
    });

    return new DefaultDeploymentService(client);
  },
});
```

`service` identifies the contract the factory implements. `deps` lists other services the factory needs. `factory` receives resolved dependencies and returns an object matching the interface.

In a backend instance, each service ref has only one selected factory implementation. If an integrator registers a custom factory, it can replace the default implementation; therefore, establish clear factory ownership and avoid registering competing factories for the same service.

If client setup needs asynchronous connections or metadata reads, `factory` can be declared `async` and return a Promise.

### 7.5 Injecting the custom service into a plugin

In the backend plugin:

```ts
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';

import { deploymentServiceRef } from '@internal/plugin-deployment-node';

export const deploymentPlugin = createBackendPlugin({
  pluginId: 'deployment',
  register(env) {
    env.registerInit({
      deps: {
        logger: coreServices.logger,
        deploymentService: deploymentServiceRef,
      },
      async init({ logger, deploymentService }) {
        logger.info('Deployment plugin initialized');

        // Route handlers and background tasks use deploymentService.
        // Business logic lives inside the service implementation.
      },
    });
  },
});
```

The plugin depends solely on the `DeploymentService` interface. It does not need to know whether the active implementation uses Argo CD, an internal API, or a fake service in tests.

### 7.6 Registering the factory and plugin in the backend

In `packages/backend/src/index.ts`:

```ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(deploymentServiceFactory);
backend.add(deploymentPlugin);

backend.start();
```

Register the factory providing the implementation before starting the backend. If no factory provides a service ref and no default factory exists, the backend cannot resolve that dependency.

In real code, import the factory and plugin from built internal packages or workspace packages. The example above focuses on registration relationships.

## 8. Choosing Plugin Scope vs. Root Scope

Backstage services have two scopes: `plugin` and `root`.

| Scope | Lifecycle | Allowed dependencies | When appropriate |
|---|---|---|---|
| `plugin` | One instance per plugin context; modules of the target plugin share that plugin's instance | Root and plugin-scoped services | Business services or per-plugin adapters |
| `root` | One instance per backend instance; always initialized | Root-scoped services only | Truly shared infrastructure at the backend root |

### 8.1 Plugin scope is the default

Example service ref omitting `scope`:

```ts
export const deploymentServiceRef = createServiceRef<DeploymentService>({
  id: 'deployment.service',
});
```

This is a plugin-scoped service. It fits when the implementation relies on plugin context, plugin-specific config, plugin-tagged logger, or plugin credentials.

### 8.2 Root scope is strictly for backend-wide concerns

If a single shared instance is genuinely required:

```ts
export const rootDeploymentRegistryRef = createServiceRef<DeploymentRegistry>({
  id: 'deployment.rootRegistry',
  scope: 'root',
});
```

A root service can depend only on root-scoped services. It is initialized even when no plugin requests it. Consequently, do not place custom services in root scope simply to "share" them.

Root-scoped services can inadvertently become a channel for sharing mutable business state across plugins. Backstage recommends preserving plugin isolation; never use root scope for direct inter-plugin communication or shared business state in production.

### 8.3 Service factories with root context

A plugin-scoped factory can use `createRootContext` for a facility shared across instance creation, such as a connection pool or shared client factory.

Root context accepts only root-scoped dependencies. It is not a mechanism for sharing business state across plugins.

Use this pattern only when there is a measurable resource or initialization reason; otherwise, a straightforward factory is easier to understand and operate.

## 9. Custom Service vs. Backend Plugin

These two options serve different boundaries.

| Criterion | Custom service | Backend plugin |
|---|---|---|
| Role | Provides business/infrastructure contract to backend code | Provides an independent capability/API |
| Consumer | Plugin or module declaring a ServiceRef dependency | Clients calling APIs over the network |
| Communication | Dependency injection inside a backend instance | HTTP/network |
| Own routes? | Not required | Usually exposes API routes or feature endpoints |
| Independently deployable? | Coupled to the backend instance containing the factory | Can run in a separate backend instance |
| Best suited for | Reusing logic, adapters, or abstractions | Standalone features with separate security/scaling boundaries |

Examples:

- `DeploymentService` used across routes and jobs of the deployment plugin: an internal custom service makes sense.
- `Deployment backend` exposing APIs consumed by the frontend or other backends: create a backend plugin.
- Plugin A needs to read state from Plugin B: call Plugin B's API over the network using discovery to find its URL. Never import Plugin B's internal implementation and call it directly.

Backend plugins are designed to run independently and communicate over the network. A service should never become a backdoor bypassing that boundary.

## 10. When to Use Extension Points and Backend Modules

If the goal is to extend an existing plugin, check for an extension point before creating a custom service.

### 10.1 Differences among static config, extension points, and services

| Extension approach | Use when | Example |
|---|---|---|
| Static configuration | Changing values or toggling existing behavior | Setting a provider URL |
| Extension point + module | Adding behavior to a specific plugin | Adding a Catalog entity provider |
| Custom service | Need a contract with an injectable implementation | Deployment lookup service |
| Backend plugin | Need an independent capability/API | Deployment API |

Extension points are provided by a plugin and usable only by modules extending that plugin. They do not have service factories like `ServiceRef`.

### 10.2 Example extension point for providers

A plugin can publish an extension point for modules to register providers:

```ts
import { createExtensionPoint } from '@backstage/backend-plugin-api';

export interface DeploymentProvider {
  getId(): string;
  listDeployments(): Promise<DeploymentSummary[]>;
}

export interface DeploymentProvidersExtensionPoint {
  addProvider(provider: DeploymentProvider): void;
}

export const deploymentProvidersExtensionPoint =
  createExtensionPoint<DeploymentProvidersExtensionPoint>({
    id: 'deployment.providers',
  });
```

The plugin registers the extension point implementation inside `register`:

The snippet below illustrates the alternative registration in this example plugin; in a real project, keep one plugin instance and merge the extension point into the same `register` callback.

```ts
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';

export const deploymentPlugin = createBackendPlugin({
  pluginId: 'deployment',
  register(env) {
    const providers: DeploymentProvider[] = [];

    env.registerExtensionPoint(
      deploymentProvidersExtensionPoint,
      {
        addProvider(provider) {
          providers.push(provider);
        },
      },
    );

    env.registerInit({
      deps: { logger: coreServices.logger },
      async init({ logger }) {
        logger.info('Installed deployment providers', {
          count: providers.length,
        });

        // Initialize consumers from the list of registered providers.
      },
    });
  },
});
```

A module can add a provider using this extension point:

```ts
import { createBackendModule } from '@backstage/backend-plugin-api';
import { deploymentProvidersExtensionPoint } from '@internal/plugin-deployment-node';

export const githubDeploymentModule = createBackendModule({
  pluginId: 'deployment',
  moduleId: 'github-provider',
  register(env) {
    env.registerInit({
      deps: {
        deployment: deploymentProvidersExtensionPoint,
      },
      async init({ deployment }) {
        deployment.addProvider(new GitHubDeploymentProvider());
      },
    });
  },
});
```

This illustrates a custom extension point defined by a plugin. Actual provider classes and lifecycles should be implemented according to system contracts.

### 10.3 Rules for backend modules

- Modules are always installed in the same backend instance as the plugin they extend.
- One module extends only one plugin.
- Modules communicate with the plugin via extension points exposed by the plugin.
- Modules can inject core services and services provided by the target plugin.
- Modules initialize before the target plugin so the plugin can use registered extensions.

Plugins should export extension points via a node library package so modules do not depend directly on the runtime plugin package.

## 11. When to Override a Core Service

Default core services cover common requirements. Overrides should only be done when behavior must change across the entire backend and the existing contract still fits.

For example, Backstage allows customizing how the Root Config Service is constructed using a built-in factory:

```ts
import { createBackend } from '@backstage/backend-defaults';
import { rootConfigServiceFactory } from '@backstage/backend-app-api';

const backend = createBackend();

backend.add(
  rootConfigServiceFactory({
    remote: { reloadIntervalSeconds: 60 },
  }),
);
```

This customizes remote configuration reloading without rewriting the entire service.

### 11.1 When a custom implementation is needed

You can register a custom factory for a core service with `createServiceFactory`. The factory must implement the interface accurately and preserve semantics expected by consumers.

Before overriding, check:

- Does the change need to apply across the entire backend?
- Does a built-in factory already support suitable options?
- Will it affect other plugins or modules?
- Does it preserve lifecycle, error handling, and scope behavior?
- Do compatibility tests need to run against the entire backend?

`PluginMetadataService` is framework-supplied and cannot be overridden.

### 11.2 Avoid overriding for a local requirement

If only the deployment plugin needs custom behavior, create a custom service or adapter scoped to that plugin. Do not replace `coreServices.logger`, `coreServices.database`, or `coreServices.auth` globally across the backend for a single local use case.

## 12. Default Factories for Exported Services

If your package publishes a service for other plugins to use, you can define `defaultFactory` inside `createServiceRef`. When a consumer uses the service without registering a custom factory, the backend uses the default implementation.

Condensed example:

```ts
import {
  createServiceFactory,
  createServiceRef,
} from '@backstage/backend-plugin-api';

export const reportServiceRef = createServiceRef<ReportService>({
  id: 'reports.service',
  defaultFactory: async service =>
    createServiceFactory({
      service,
      deps: {},
      factory: () => new DefaultReportService(),
    }),
});
```

Inside the `defaultFactory` callback, pass the `service` parameter into `createServiceFactory`. Do not reference `reportServiceRef` directly inside the callback, as that can create a circular reference.

Default factories are convenient for public services that consumers should use immediately. However, Backstage documentation warns that dependency version ranges can cause a service package to be installed in multiple copies, yielding multiple implementation instances. If a service requires a strict singleton or a single shared root context, consider requiring consumers to register the factory explicitly instead of providing a default factory.

## 13. Dependency Graph and Startup Errors

The backend system initializes services according to the dependency graph. If a factory depends on an unregistered service, the backend cannot initialize its consumers.

Circular dependencies between service factories are also unsupported.

Example valid graph:

```mermaid
flowchart TD
  CONFIG["coreServices.rootConfig"] --> CLIENT["DeploymentApiClient"]
  LOGGER["coreServices.logger"] --> CLIENT
  CLIENT --> SERVICE["DeploymentServiceFactory"]
  SERVICE --> PLUGIN["Deployment Plugin"]
```

Invalid graphs typically occur when:

- Service A depends on Service B.
- Service B in turn depends on Service A.
- Plugin A injects a service with no registered factory.
- A factory requests a plugin-scoped service while the factory itself is root-scoped.
- A module depends on an extension point belonging to a different plugin.

When backend startup fails, inspect dependency resolution errors before tweaking business logic. Never work around errors by creating duplicate factory IDs or registering multiple implementations for the same singleton service.

## 14. Security and Service Configuration

Custom services often call providers, databases, or internal APIs. Design data boundaries and credentials carefully.

### 14.1 Keep secrets out of service interfaces

Interfaces should accept business inputs such as `entityRef`, `environment`, or `operationId`. Credentials should be injected through auth/client abstractions rather than passing arbitrary tokens from the frontend.

Never log API tokens, OAuth secrets, private keys, Authorization headers, raw configuration objects containing secrets, or provider responses holding sensitive data.

### 14.2 Apply least privilege

- Each provider integration should use an appropriately scoped service account.
- Separate credentials per environment when privileges differ.
- Grant only the read or action permissions the service genuinely requires.
- Maintain rotation and revocation procedures.
- Do not use a shared admin token across plugins when permissions can be scoped.

### 14.3 Preserve tenant and plugin context

If a service reads data by tenant, namespace, or entity owner, validate scope on the backend. Never trust a client-supplied tenant ID or owner ref without verifying it against the resource and caller identity.

If a service is shared across multiple plugins, the contract must specify caller context, resource scope, and permission responsibilities. Do not assume all consumers share the same privileges.

### 14.4 Handling provider errors

Services should normalize provider failures into meaningful results or exceptions for consumers:

- Timeouts and network unavailability.
- Authentication/authorization failures from the provider.
- Resource not found.
- Rate limits.
- Conflicts or invalid states.
- Provider responses failing schema validation.

Never return raw upstream errors that might expose internal URLs, headers, or tokens. Log correlation IDs to trace requests between Backstage and the provider.

## 15. Testing Custom Services and Plugins

Backstage provides `@backstage/backend-test-utils` for testing backend plugins, modules, and service factories.

### 15.1 Using mock core services

`mockServices` offers factories and mocks for many core services. Pass mocks into `startTestBackend` to verify plugins interact with dependencies as expected.

Example:

```ts
import {
  mockServices,
  startTestBackend,
} from '@backstage/backend-test-utils';
import { createServiceFactory } from '@backstage/backend-plugin-api';
import { deploymentServiceRef } from '@internal/plugin-deployment-node';
import { deploymentPlugin } from './plugin';

const testDeploymentServiceFactory = createServiceFactory({
  service: deploymentServiceRef,
  deps: {},
  factory: () => ({
    getByEntity: async () => [],
    trigger: async () => ({ operationId: 'test-operation' }),
  }),
});

it('starts with test configuration', async () => {
  const { server } = await startTestBackend({
    features: [
      deploymentPlugin(),
      testDeploymentServiceFactory,
      mockServices.rootConfig.factory({
        data: {
          deployment: {
            baseUrl: 'http://deployment.test',
          },
        },
      }),
      mockServices.logger.factory(),
    ],
  });

  expect(server).toBeDefined();
});
```

This example assumes the plugin registers a corresponding health route. In real tests, use the routes and payloads of the plugin you are building.

### 15.2 Testing service implementations independently

For `DeploymentService`, test:

- Status normalization from the provider.
- Invalid entity refs.
- Provider timeouts or rate limits.
- Successful and failed triggers.
- Idempotency when requests are retried.
- No secrets written to logs.
- No raw provider responses leaked to the API.

### 15.3 Testing dependency injection

Verify that the plugin starts when a factory is registered, produces a clear error when a required factory is missing, passes expected config/logger/client to the factory, swaps implementations when overridden, has no circular dependencies, instantiates plugin-scoped services per scope, and initializes modules before their target plugin.

### 15.4 Mocking HTTP integrations with MSW

If a service calls an HTTP provider, use MSW to intercept actual client requests and return stubbed responses. This tests URLs, methods, headers, payloads, and error mapping without hitting production systems.

## 16. Operations and Upgrading Services

A service contract is an API that consumers rely on. When modifying the interface, evaluate the impact on all plugins and modules using that service.

### 16.1 Contract versioning

- Prefer options objects over adding positional parameters.
- Return clearly typed result objects.
- Keep interfaces small and focused.
- Add new methods backward-compatibly whenever possible.
- When breaking changes are required, introduce a new contract/ref and migration path.
- Export interfaces and service refs from an appropriate node/library package.

### 16.2 Resource management

Services may own HTTP clients, connection pools, or background resources. Use appropriate lifecycle hooks to close resources on plugin/backend shutdown.

Do not create a new client or timer per request when one can be safely reused per scope. Likewise, do not store mutable business state in process memory if the backend runs multiple replicas.

### 16.3 Monitoring services

Emit structured logs with correlation IDs, provider names, and operations. Monitor latency, error rates, timeouts, provider rate limits, database pool saturation, cache hit/miss ratios, and background job failures.

Metrics/tracing APIs are currently alpha in the documentation; check version readiness before building long-term telemetry foundations on them.

## 17. Common Errors and Troubleshooting

| Symptom | Possible cause | Resolution |
|---|---|---|
| Backend fails to resolve service | No factory registered and no default factory | Register a factory in the backend instance |
| Service dependency fails to initialize | Missing dependency provider | Check `deps` and corresponding factories |
| Backend reports circular dependency | Service A and Service B depend on each other | Split contracts or invert the dependency |
| Consumer gets unexpected instance | Plugin-scoped service ref creates separate instances | Inspect scope and consumer count |
| State shared unexpectedly | Misusing root scope or root context | Keep plugin scope and avoid sharing business state |
| Custom service used instead of plugin API | Using DI to call another plugin's implementation directly | Expose an API and call via network/discovery |
| Module fails to initialize | Module targets wrong plugin or target plugin missing | Install module in same backend instance as target plugin |
| Extension point fails to resolve | Plugin did not register extension point or ID mismatch | Check contract and `registerExtensionPoint` |
| Config key has no value | Wrong path or missing config schema/value | Verify key and `rootConfig` |
| Tests hit real provider | HTTP requests not mocked | Use MSW and reject unhandled requests |
| Core service override affects other plugins | Implementation replaced backend-wide | Override only for truly cross-cutting changes |
| Service factory creates multiple instances | Default factory with multiple package versions | Review singleton assumptions and explicit factory registration |
| Plugin shutdown leaves client open | Missing lifecycle cleanup | Register shutdown hook to close resources |
| Deprecated core service warning | Using older APIs like `identity` or `tokenManager` | Migrate to `auth` and `userInfo` as appropriate |

## 18. Hands-on Practice: Choosing Core vs. Custom Services for Deployment

### Context

DEVOPS_BACKSTAGE needs to display deployment status for Components and allow service owners to trigger staging deployments. The external provider is an internal deployment API. The plugin must read config, write logs, call the provider, store operation metadata, and run a periodic refresh task.

### Part A — Classifying requirements

| Requirement | Choice |
|---|---|
| Read provider base URL | `coreServices.rootConfig` |
| Write logs | `coreServices.logger` |
| Persist operation metadata | `coreServices.database` |
| Cache provider status | `coreServices.cache` |
| Periodic refresh | `coreServices.scheduler` |
| Authenticate user requests | `coreServices.httpAuth` |
| Check trigger authorization | `coreServices.permissions` |
| Call deployment API | Custom `DeploymentApiClient` |
| Normalize deployment business logic | Custom `DeploymentService` |

### Part B — Building the custom service

1. Create the `DeploymentService` interface in the node package.
2. Create `deploymentServiceRef`.
3. Implement `DefaultDeploymentService` using the provider client.
4. Create `deploymentServiceFactory` injecting config and logger.
5. Inject the service ref into the deployment backend plugin.
6. Register the factory and plugin in the backend entry point.

### Part C — Building routes

1. Create a route to read deployments by entity ref.
2. Validate entity ref and environment.
3. Call `deploymentService.getByEntity`.
4. Use the permission framework if data is restricted by owner or team.
5. Never return provider credentials or raw responses to the frontend.

### Part D — Building the trigger flow

1. Create a staging trigger endpoint.
2. Authenticate the caller using `httpAuth`.
3. Check the `deployment.trigger` permission.
4. Extract the actor from the trusted user context.
5. Call `deploymentService.trigger`.
6. Persist the operation ID and status via the database service.
7. Return HTTP 202 with the operation ID.
8. Use the scheduler to refresh status according to operational policy.

### Part E — Testing and extension decisions

1. Mock `rootConfig` and `logger` in `startTestBackend`.
2. Mock the HTTP provider with MSW.
3. Test timeouts, 401, 403, 404, and rate limits.
4. Test that permission DENY does not trigger the provider.
5. Test the service factory and dependency resolution.
6. If additional providers are needed for the same plugin, evaluate extension points and modules.
7. If other systems need access to deployment capabilities, consider exposing a backend API over the network.

### Completion criteria

- Correctly identify core services for config, logging, database, cache, scheduler, auth, and permissions.
- Know when static configuration is sufficient.
- Distinguish custom services from backend plugins.
- Define service interfaces and ServiceRefs.
- Create service factories and inject core dependencies.
- Choose plugin scope vs. root scope appropriately.
- Know when to use extension points and modules.
- Preserve plugin isolation and call APIs over the network when needed.
- Test with mock core services and HTTP stubs.
- Plan for secrets, lifecycles, errors, and contract upgrades.

### Self-check questions

1. What is a core service and through which object is it accessed?
2. Why use `coreServices.database` instead of opening your own database connection?
3. When is static configuration enough to meet a requirement?
4. How do `ServiceRef` and service factory differ in responsibility?
5. Why should service interfaces stay small and use options objects?
6. How does `plugin` service scope differ from `root`?
7. Why can a root-scoped service depend only on root-scoped services?
8. When should you build a backend plugin instead of a custom service?
9. How does an extension point differ from a service reference?
10. Why must a backend module be installed alongside its target plugin?
11. Why shouldn't a custom service be used to call another plugin's implementation directly?
12. How do `startTestBackend` and `mockServices` support testing?

## 19. References

- [Backstage — Backend Services](https://backstage.io/docs/backend-system/architecture/services/)
- [Backstage — Core Backend Service APIs](https://backstage.io/docs/backend-system/core-services/)
- [Backstage — Backend Plugins](https://backstage.io/docs/backend-system/architecture/plugins/)
- [Backstage — Backend Plugin Extension Points](https://backstage.io/docs/backend-system/architecture/extension-points/)
- [Backstage — Plugin Modules](https://backstage.io/docs/backend-system/architecture/modules/)
- [Backstage — Building Backends and Custom Service Implementations](https://backstage.io/docs/backend-system/building-backends/)
- [Backstage — Testing Backend Plugins and Modules](https://backstage.io/docs/backend-system/building-plugins-and-modules/testing/)
- [Backstage — Core Service APIs](https://backstage.io/api/stable/modules/_backstage_backend-plugin-api.index.coreServices.html)
- [Backstage — createServiceRef API](https://backstage.io/api/stable/functions/_backstage_backend-plugin-api.index.createServiceRef.html)

> **Version note:** The list of core services, API statuses, and package exports may vary by release. Current documentation marks `identity` and `tokenManager` deprecated; `metrics`, `tracing`, and certain Actions APIs are in alpha. Verify API docs and installed package versions before implementing. This lesson focuses on service selection and design and has not undergone a dedicated Content QA pass.
