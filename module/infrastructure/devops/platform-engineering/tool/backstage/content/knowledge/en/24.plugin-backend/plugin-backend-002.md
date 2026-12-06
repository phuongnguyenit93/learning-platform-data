# Declaring Dependencies on Core Services via registerInit

## Learning Objectives

After this lesson, you will be able to:

1. Explain the role of registerInit in a backend plugin's lifecycle.
2. Declare dependencies using deps and coreServices from the @backstage/backend-plugin-api package.
3. Receive injected services in the init parameter.
4. Use logger, root config, HTTP router, database, cache, and other common core services.
5. Distinguish between a service reference, a service implementation, and plugin-scoped vs. root-scoped services.
6. Understand how the backend resolves dependencies and handles errors when a service is missing.
7. Test plugins using startTestBackend and mockServices.
8. Avoid common mistakes when declaring dependencies in the new backend system.

> **DEVOPS_BACKSTAGE Context:** A developer portal combines the Software Catalog, ownership metadata, Software Templates, and TechDocs into a self-service experience, while also integrating DevOps tools, identity management, and secure deployments. Backend plugins connect these capabilities to external systems. Declaring core services via registerInit lets plugins share logging, configuration, databases, HTTP routing, and foundational utilities in a strongly typed, testable way where implementations can be easily swapped.

## 1. Why Do Plugins Need to Declare Dependencies?

A backend plugin typically requires several foundational capabilities:

- Writing logs during startup, request handling, or failures.
- Reading environment-specific configuration.
- Registering HTTP routes for the frontend or other plugins to call.
- Persisting data to a database.
- Caching data fetched from external systems.
- Scheduling background jobs.
- Reading user identity and checking permissions.
- Reading content from permitted repositories or URLs.

Backstage provides these capabilities through **backend services**. A plugin requests a service using a service reference, and the backend supplies the appropriate implementation when the plugin initializes.

General flow:

```mermaid
flowchart TD
    DEF[createBackendPlugin] --> REG[register callback]
    REG --> DECL[registerInit: declare deps]
    DECL --> RESOLVE[Backend resolves ServiceRefs]
    RESOLVE --> INIT[init receives service instances]
    INIT --> USE[Plugin uses logger/config/database/http]
    USE --> RUN[Backend serves requests and tasks]
```

The key point: the plugin describes **which services it needs**; the backend is responsible for locating and instantiating the implementations. A plugin does not instantiate its own logger, database connection, or HTTP server inside the register function.

## 2. Structure of registerInit

In the new backend system, a plugin is typically created with createBackendPlugin. The register callback declares the plugin's surface, including its initialization function via env.registerInit.

Minimal example:

```ts
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';

export const examplePlugin = createBackendPlugin({
  pluginId: 'example',

  register(env) {
    env.registerInit({
      deps: {
        logger: coreServices.logger,
      },

      async init({ logger }) {
        logger.info('Example plugin initialized');
      },
    });
  },
});
```

There are four parts to distinguish:

| Component | Role |
| --- | --- |
| register(env) | Declares the plugin, service dependencies, and extension points |
| env.registerInit(...) | Registers the initialization function to run when the backend starts |
| deps | Maps dependency names to service references |
| init({ ... }) | Receives resolved implementations from the backend and performs initialization |

registerInit takes an object containing deps and init. The init function can be async so the plugin can await database clients, routers, or other required resources.

### 2.1. Keys in deps Become Keys in init

Example:

```ts
env.registerInit({
  deps: {
    logger: coreServices.logger,
    config: coreServices.rootConfig,
    http: coreServices.httpRouter,
  },

  async init({ logger, config, http }) {
    logger.info(config.getString('backend.baseUrl'));
    // Use http to register the router.
  },
});
```

In the example above:

- logger is the alias chosen by the plugin, mapped to coreServices.logger.
- config is the alias for coreServices.rootConfig.
- http is the alias for coreServices.httpRouter.

Key names in deps must match the properties destructured in the init parameter. TypeScript infers each service's type from its corresponding ServiceRef.

You can choose aliases that make sense for your plugin. For example, database: coreServices.database creates a database property in init; you do not have to match the exact property name exported on coreServices.

### 2.2. Declare Only the Dependencies You Actually Need

A plugin that only logs needs only coreServices.logger. Do not request database, cache, or user identity if the plugin does not use them.

Declaring minimal dependencies helps:

- Clarify the plugin's responsibilities.
- Reduce the number of services that must be mocked in tests.
- Lower coupling to infrastructure.
- Make it immediately obvious to readers which capabilities the plugin requires.
- Detect missing dependencies early when the backend resolves the graph.

## 3. Service References and Dependency Injection

### 3.1. What Is a ServiceRef?

A ServiceRef is a named, typed reference to a service interface. It is not the running implementation itself.

For example:

- coreServices.logger is a reference to LoggerService.
- coreServices.database is a reference to DatabaseService.
- coreServices.httpRouter is a reference to HttpRouterService.

The backend uses the reference to locate a service factory that provides the corresponding implementation. After resolving it, the backend passes that instance into init.

This establishes dependency injection: the plugin depends on a service interface rather than instantiating a concrete class directly.

### 3.2. Service Factories

A service factory is responsible for creating the implementation for a ServiceRef. The backend installs factories into the backend instance. For core services, the default backend already supplies the corresponding factories.

If a plugin depends on a custom or third-party service, the backend must install the factory providing that service. If no factory provides a reference, the backend cannot resolve the dependency and startup fails.

With a standard backend created via createBackend from @backstage/backend-defaults, core service factories are installed by default. You only need to declare the references in deps; you do not need to manually register factories for logger, database, or HTTP router. For a custom ServiceRef, the backend must install its corresponding factory via backend.add(...).

### 3.3. Available Core Services

Core services are exported via the coreServices object from @backstage/backend-plugin-api. Commonly used services include:

| Service reference | Purpose |
| --- | --- |
| coreServices.logger | Plugin-scoped logger |
| coreServices.rootConfig | Reads configuration from app-config |
| coreServices.httpRouter | Registers the plugin's HTTP routes |
| coreServices.database | Obtains a Knex client for the plugin's own database |
| coreServices.cache | Key/value cache namespaced to the plugin |
| coreServices.scheduler | Registers scheduled tasks |
| coreServices.discovery | Resolves base URLs of other plugins/backends |
| coreServices.urlReader | Reads content from permitted URLs or repositories |
| coreServices.httpAuth | Authenticates HTTP request credentials |
| coreServices.userInfo | Retrieves user info and ownership claims |
| coreServices.auth | Issues and verifies credentials/service tokens |
| coreServices.permissions | Integrates with the permission framework |
| coreServices.auditor | Records audit events following backend conventions |

The list and APIs can vary across Backstage releases. Check the core services documentation and package versions of your Backstage instance before adding dependencies.

Some older services such as identity or tokenManager are deprecated in current documentation; for authentication and service credentials, use auth, httpAuth, and userInfo depending on the use case.

## 4. Example: Logger, Config, and HTTP Router

A backend plugin commonly needs logging, configuration reading, and route registration. The following example combines these three dependencies in a single registerInit.

```ts
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';
import { Router } from 'express';

export const deploymentPlugin = createBackendPlugin({
  pluginId: 'deployment',

  register(env) {
    env.registerInit({
      deps: {
        logger: coreServices.logger,
        config: coreServices.rootConfig,
        http: coreServices.httpRouter,
      },

      async init({ logger, config, http }) {
        const enabled =
          config.getOptionalBoolean('deployment.enabled') ?? true;

        if (!enabled) {
          logger.info('Deployment plugin is disabled');
          return;
        }

        const router = Router();

        router.get('/status', (_req, res) => {
          res.json({ enabled: true });
        });

        http.use(router);
        logger.info('Deployment plugin initialized');
      },
    });
  },
});
```

When the backend mounts the HTTP router of the deployment plugin, the /status route is served under the /api/deployment prefix. Therefore, the frontend can call /api/deployment/status.

### 4.1. Plugin Configuration

By convention, a plugin's configuration should sit under a key matching its plugin ID:

```yaml
deployment:
  enabled: true
  refreshIntervalSeconds: 60
```

The plugin reads values through the root config service:

```ts
const enabled =
  config.getOptionalBoolean('deployment.enabled') ?? true;

const refreshInterval = config.getOptionalNumber(
  'deployment.refreshIntervalSeconds',
) ?? 60;
```

rootConfig reads the overall Backstage configuration. A plugin should read only keys within its own scope and define a configuration schema for its keys so Backstage can validate configuration at startup.

Never log tokens, passwords, or secret contents when reading config. If a sensitive value is supplied via configuration, pass it only to the client that needs it and never return it to the frontend.

### 4.2. HTTP Router and Authentication

coreServices.httpRouter provides a dedicated router for the plugin. Routes are mounted under /api/ followed by the actual plugin ID—for example, /api/deployment—and carry a default auth policy requiring valid credentials, typically accepting user or service credentials.

For example, normal routes do not need to be opened as unauthenticated:

```ts
const router = Router();

router.get('/status', (_req, res) => {
  res.json({ status: 'ok' });
});

http.use(router);
```

Only allow unauthenticated access for genuinely public routes, such as a health endpoint called by monitoring infrastructure without a token. Adding an unauthenticated auth policy changes the access boundary and should be reviewed carefully.

## 5. Using the Database Service

A plugin that needs persistence should use coreServices.database instead of creating its own database connection.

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
        database: coreServices.database,
      },

      async init({ logger, database }) {
        const knex = await database.getClient();

        const model = new DeploymentStore(knex);

        logger.info('Deployment database client initialized');

        // Register routers or internal services that use model.
      },
    });
  },
});
```

database.getClient() returns a Knex client that the plugin uses to run queries. Backstage manages database connections and configuration per plugin; shared configuration lives under backend.database in app-config.

Each plugin receives its own logical database keyed by plugin ID. This organization isolates plugin data and lets operators manage connection settings centrally.

Note: the database service does not automatically manage schema migrations for a plugin. The plugin must choose and implement its own migration mechanism, such as Knex migrations, along with backup and compatible schema upgrade plans.

## 6. Other Common Core Services

### 6.1. Cache Service

The Cache service provides a key/value store namespaced to the plugin:

```ts
env.registerInit({
  deps: {
    cache: coreServices.cache,
    logger: coreServices.logger,
  },

  async init({ cache, logger }) {
    await cache.set('deployment:last-refresh', '2026-11-30', {
      ttl: 60_000,
    });

    const lastRefresh = await cache.get('deployment:last-refresh');
    logger.info('Last refresh loaded', { lastRefresh });
  },
});
```

TTL in the example is in milliseconds. Caching is suitable for reproducible data, temporary query results, or reducing load on external systems. Do not use cache as the sole durable store for persistent data.

### 6.2. Scheduler Service

If a plugin needs background tasks, declare the scheduler service and register tasks in init. Conceptual example:

```ts
env.registerInit({
  deps: {
    scheduler: coreServices.scheduler,
    logger: coreServices.logger,
  },

  async init({ scheduler, logger }) {
    await scheduler.scheduleTask({
      id: 'deployment-refresh',
      frequency: { minutes: 5 },
      timeout: { minutes: 2 },
      fn: async () => {
        logger.info('Refreshing deployment metadata');
      },
    });
  },
});
```

This example only illustrates the dependency and where tasks are registered. In a real plugin, use the scheduler API matching your Backstage release, define a stable task ID, and configure retries, timeouts, and behavior across multiple backend replicas. Do not create separate in-process timers if the job must be coordinated across multiple replicas.

### 6.3. Discovery Service

coreServices.discovery is used to resolve URLs of other backend plugins. When a plugin needs to call the Catalog or Scaffolder API, use service discovery instead of hard-coding base URLs in code.

### 6.4. URL Reader Service

coreServices.urlReader reads content from URLs/repositories according to Backstage's configured reader providers. It is useful for plugins that fetch documentation or metadata from Git providers. Respect the URL reader's allowlist, credentials, and network restrictions.

### 6.5. HTTP Auth and User Info

coreServices.httpAuth authenticates request credentials. coreServices.userInfo resolves user credentials into a User entity reference and ownership claims.

Example:

```ts
env.registerInit({
  deps: {
    http: coreServices.httpRouter,
    httpAuth: coreServices.httpAuth,
    userInfo: coreServices.userInfo,
  },

  async init({ http, httpAuth, userInfo }) {
    const router = Router();

    router.get('/me', async (req, res) => {
      const credentials = await httpAuth.credentials(req, {
        allow: ['user'],
      });

      const user = await userInfo.getUserInfo(credentials);

      res.json({
        userEntityRef: user.userEntityRef,
        ownershipEntityRefs: user.ownershipEntityRefs,
      });
    });

    http.use(router);
  },
});
```

allow: ['user'] requires the request to carry user credentials. If an endpoint accepts service credentials or other principal types, design an appropriate policy and do not assume every request represents an individual user.

Retrieving identity does not automatically grant read or write access to data. The plugin must still enforce authorization for resources/actions via the Permission Framework and target-system permissions.

## 7. Service Scope and Lifecycle

### 7.1. Plugin-Scoped and Root-Scoped

Backend services can have one of two scopes:

| Scope | Meaning |
| --- | --- |
| plugin | Separate instance per plugin |
| root | Shared instance across a backend instance |

Many core services have plugin-scoped instances. For example, coreServices.logger provides a logger bound to the plugin context so log lines include the plugin ID. coreServices.rootLogger is the backend-level logger; in regular plugins, prefer coreServices.logger.

coreServices.rootConfig is a root-scoped service because configuration is shared across the backend. Some services exist as root/plugin-scoped pairs to support shared implementations with per-plugin instances.

Service scope also affects the dependency graph: root-scoped services can depend only on root-scoped services, whereas plugin-scoped services can depend on both root-scoped and plugin-scoped services. In regular plugins, prefer plugin-scoped services when a choice is available.

### 7.2. How the Backend Resolves Dependencies

When the backend starts:

1. The backend collects all registered plugins, modules, and service factories.
2. Each plugin declares its ServiceRefs in deps.
3. The backend finds the factory providing each reference.
4. The backend instantiates services according to the dependency graph and scopes.
5. The backend passes the resolved instances into init.
6. Each plugin performs initialization and registers its routers or tasks.

If a dependency lacks a provider or the dependency graph contains an invalid cycle, the backend cannot initialize successfully. Check startup errors to see which service reference has no provider.

### 7.3. register and init Are Different Phases

register is used to declare the plugin and its dependencies. Never invoke service instances inside register, because instances are only supplied by the backend during init.

init runs when the backend starts and can perform async work. If a plugin needs resources ready before serving requests, initialize them inside init and await the promises so they complete before the backend begins handling traffic.

With backend modules, a module can extend a plugin through an extension point. Modules for a plugin are initialized before the target plugin so the plugin can receive the registered extensions. This mechanism differs from a plugin directly depending on a core service.

Inside a module, deps can combine core service references and extension points exported by the target plugin. Other backend plugins must never import internal implementations to call directly; plugins communicate over HTTP APIs. When you need to extend a plugin, use a backend module and the extension point published for that purpose.

## 8. Testing registerInit and Service Injection

Backstage provides the @backstage/backend-test-utils package. startTestBackend boots a backend harness populated with mocked core services; tests can override any services they need to control.

Example testing configuration and an HTTP route:

```ts
import { mockServices, startTestBackend } from '@backstage/backend-test-utils';
import request from 'supertest';
import { deploymentPlugin } from './plugin';

describe('deploymentPlugin', () => {
  it('serves status using injected configuration', async () => {
    const { server } = await startTestBackend({
      features: [
        deploymentPlugin(),
        mockServices.rootConfig.factory({
          data: {
            deployment: {
              enabled: true,
            },
          },
        }),
      ],
    });

    const response = await request(server).get(
      '/api/deployment/status',
    );

    expect(response.status).toBe(200);
    expect(response.body).toEqual({ enabled: true });
  });
});
```

This single test verifies multiple aspects in one flow:

- The plugin is registered in the test backend.
- The rootConfig mock supplies test data.
- registerInit receives the resolved config dependency.
- The HTTP router mounts the route under the right prefix.
- The endpoint returns the expected response.

You can use mockServices.logger.mock() to assert log calls or mockServices.database.factory(...) to provide a test Knex instance. For HTTP calls to external systems, intercept requests with MSW so tests never send real external traffic.

## 9. Common Errors

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| TypeScript reports property does not exist in init | Destructured name does not match key in deps | Align aliases between deps and init parameters |
| Backend fails to resolve a service | ServiceRef has no factory provider | Check core service or install the custom service factory |
| Plugin fails to read config | Wrong key or wrong config path | Check plugin ID and key in app-config |
| Route does not appear | HTTP router not injected or http.use not called | Check coreServices.httpRouter and router mounting |
| Route returns 401 | Request lacks valid credentials | Check auth policy and request token |
| Database fails to connect | Incorrect backend database config or credentials | Check backend.database and deployment environment |
| Migrations do not run | Assuming database service migrates schemas automatically | Add migration logic to the plugin |
| Background task runs multiple times | Each replica creates its own timer | Use the scheduler service with a stable task ID |
| Test ignores fake config | Forgot to override rootConfig factory in test | Use mockServices.rootConfig.factory |
| Plugin starts too early or fails init | Async initialization not awaited or throws | Await necessary work and inspect startup logs |

## 10. Hands-on Exercise: Deployment Plugin Using Multiple Core Services

**Context:** DEVOPS_BACKSTAGE needs an internal backend plugin to expose deployment status to the frontend. The plugin reads configuration, writes logs, exposes an HTTP API, and caches the latest refresh timestamp.

**Tasks:**

1. Create a backend plugin with pluginId: deployment.
2. Inside register, call env.registerInit.
3. Declare logger, config, httpRouter, and cache in deps.
4. Inside init, check deployment.enabled from root config.
5. If the plugin is disabled, log it and return from init.
6. If enabled, register the /status route via the HTTP router service.
7. Write the latest refresh timestamp to cache with a TTL.
8. Add the database dependency if you want to persist deployment history.
9. Test the route using startTestBackend and mockServices.rootConfig.factory.
10. Test requests without credentials and requests with credentials.
11. Test configuration missing keys and verify default behavior.
12. Document the dependencies and why each one is required.

Documentation template:

```markdown
# Deployment Plugin Core Service Dependencies

Plugin:
- Plugin ID:
- Backend package:
- Backstage release:

Dependencies:
- logger:
- rootConfig:
- httpRouter:
- cache:
- database (if needed):

Initialization:
- Config key:
- Default behavior:
- Registered routes:
- Background tasks:

Testing:
- Test backend:
- Mock services:
- HTTP request:
- Expected response:
- Authentication behavior:

Operational notes:
- Database migration:
- Cache TTL:
- Scheduler behavior:
- Startup failure handling:
```

### Self-Assessment Criteria

- Correctly declare deps using ServiceRefs from coreServices.
- Alias names in deps match properties destructured in init.
- No service instances used inside register.
- Configuration read under the plugin ID with clear defaults.
- HTTP routes registered via coreServices.httpRouter.
- Database and cache added only when required by the use case.
- Understand that the backend resolves service dependencies automatically at startup.
- Injection verified via startTestBackend and mock services.

## 11. Connection to DEVOPS_BACKSTAGE Capabilities

Declaring core service dependencies is the foundation for consistent backend plugins in the developer portal:

- **Software Catalog:** plugins can read metadata, process entities, and expose custom APIs.
- **Software Templates:** backend actions can use logger, config, database, and permission services.
- **TechDocs:** plugins integrating repositories or documentation can use URL reader and cache.
- **API Catalog:** backend services can expose routes to query API metadata.
- **Identity and Permission:** plugins use HTTP auth, user info, and permission services for authentication and authorization.
- **CI/CD and cloud integrations:** plugins use scheduler, database, cache, discovery, and auth to integrate operational systems.
- **Platform operations:** core services standardize logging, configuration, database connections, health checks, and lifecycle management.

When plugins clearly declare dependencies in registerInit, the backend can manage the lifecycle and implementations of shared services. This structure makes plugins easier to test, easier to mock in test environments, and easier to operate in DEVOPS_BACKSTAGE.

## References

Official Backstage documentation:

- [Backend Plugins](https://backstage.io/docs/backend-system/architecture/plugins/): createBackendPlugin, registerInit, deps, and init.
- [Building Backend Plugins and Modules](https://backstage.io/docs/backend-system/building-plugins-and-modules/): plugin structure, dependency declarations, and service usage.
- [Backend Services](https://backstage.io/docs/backend-system/architecture/services/): ServiceRef, service factories, dependency injection, and service scopes.
- [Core Services](https://backstage.io/docs/backend-system/core-services/): core services catalog and usage guide.
- [Root Config Service](https://backstage.io/docs/backend-system/core-services/root-config/): reading app-config via coreServices.rootConfig.
- [HTTP Router Service](https://backstage.io/docs/backend-system/core-services/http-router/): registering HTTP routes and auth policies.
- [Database Service](https://backstage.io/docs/backend-system/core-services/database/): database access and connection pools.
- [Cache Service](https://backstage.io/docs/backend-system/core-services/cache/): plugin-namespaced caching.
- [Testing Backend Plugins and Modules](https://backstage.io/docs/backend-system/building-plugins-and-modules/testing/): startTestBackend, mockServices, and HTTP/API testing.
