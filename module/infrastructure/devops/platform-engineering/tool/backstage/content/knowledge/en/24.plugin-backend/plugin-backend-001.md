# Initializing a Backend Plugin and Registering It in a Backend Instance

## 1. Lesson Objectives

In the **DEVOPS_BACKSTAGE** module, Backstage combines the **Software Catalog**, ownership metadata, **Software Templates**, and **TechDocs** to build a self-service developer portal. When the portal needs to integrate with a CI/CD system, SCM, Kubernetes, or an internal API, the Platform team can package the server-side logic as a **backend plugin**.

A backend plugin provides server-side APIs and business logic. It can read configuration, write logs, access a database, authenticate requests, call other services, and register HTTP routes. After creating a plugin, you must add it to a **backend instance** so Backstage can initialize it and serve its endpoints.

This lesson focuses on Backstage's current backend system. Learners will practice:

1. Distinguishing between a backend instance, a plugin, a module, and a core service.
2. Creating a backend plugin package using the Backstage CLI.
3. Initializing a plugin with `createBackendPlugin`.
4. Declaring dependencies and receiving services via dependency injection.
5. Creating an HTTP router and registering endpoints.
6. Adding a plugin to the backend using `backend.add`.
7. Reading configuration, handling authentication, and securing APIs.
8. Extending a plugin with modules and extension points.
9. Testing endpoints, services, and interactions with external systems.
10. Understanding how to maintain legacy plugins during a migration.

## 2. Backend Instances and Backend Plugins Are Two Different Components

A **backend instance** is the packaged and deployed unit. It wires together the plugins, modules, and service factories needed to form a working backend. The instance itself does not contain specific business functionality.

A **backend plugin** provides an independent group of capabilities. For example:

- The Catalog backend manages the Software Catalog API and entity processing.
- The Scaffolder backend runs tasks to create repositories and scaffold services.
- The Kubernetes backend queries the Kubernetes API to display workloads.
- An internal Release Insights plugin provides an API that reads release status from a CI/CD system.

One backend instance can contain multiple plugins. When you need to scale or isolate resources, an organization can also deploy multiple separate backend instances—for example, one backend for Catalog and another for Scaffolder.

~~~mermaid
flowchart TB
  Instance["Backend instance<br/>deployment unit"]
  Catalog["Catalog backend plugin"]
  Scaffolder["Scaffolder backend plugin"]
  Kubernetes["Kubernetes backend plugin"]
  Internal["Release Insights plugin"]
  Services["Core services<br/>logger / config / database / HTTP"]
  Instance --> Catalog
  Instance --> Scaffolder
  Instance --> Kubernetes
  Instance --> Internal
  Catalog --> Services
  Scaffolder --> Services
  Kubernetes --> Services
  Internal --> Services
~~~

Plugins are designed to be independent and communicate with each other over HTTP/APIs. Do not directly import another plugin's internal implementation to call business logic. If two plugins need to share functionality, design an appropriate API/service or use a module to extend the target plugin through an extension point.

## 3. Plugins, Modules, and Services

| Component | Role | When to use |
| --- | --- | --- |
| **Backend instance** | Wires and starts backend features | Creating a backend application for deployment |
| **Backend plugin** | Provides independent functionality and APIs | Building a server-side integration or capability |
| **Backend module** | Adds to or modifies a plugin's behavior via an extension point | Adding a processor, provider, action, or adapter to an existing plugin |
| **Core service** | Provides shared utilities such as logger, config, database, and HTTP router | When a plugin needs foundational infrastructure |
| **Custom service** | Packages an injectable interface and implementation | When multiple plugins need an internal capability or swappable implementation |
| **Extension point** | Contract for modules to register functionality with a target plugin | When a plugin wants to allow controlled extensibility |

A module extends only a single target plugin and must be installed in the same backend instance as that plugin. The module interacts with the plugin through the extension point published by the plugin; it does not call the plugin's private implementation directly.

## 4. Creating a Backend Plugin Package

Backstage recommends developing plugins inside a Backstage monorepo. Even when building only a single plugin, a standard workspace helps manage packages, dependencies, tests, and builds consistently.

From the root directory of the Backstage project, run:

~~~sh
yarn new
~~~

Select the `backend-plugin` template, then enter the plugin details. The CLI generates a package structured like:

~~~text
plugins/
└── release-insights-backend/
    ├── package.json
    ├── README.md
    ├── src/
    │   ├── plugin.ts
    │   └── index.ts
    └── dev/
        └── index.ts
~~~

The package name typically follows the form:

~~~text
@internal/plugin-release-insights-backend
~~~

Some conventions:

- The plugin ID should be short, lowercase, and kebab-case, for example `release-insights`.
- The plugin ID does not include the `-backend` suffix.
- The plugin ID in `createBackendPlugin` must match the package ID after stripping the scope and package suffix.
- Each backend plugin package should export the plugin factory as the default export from its entry point.
- Do not give a plugin the same ID as another plugin in the same backend.

The CLI scaffolds the package and initial files. Read the generated structure in your actual workspace before adding dependencies or modifying the template.

## 5. Initializing a Plugin with createBackendPlugin

The new backend system uses `createBackendPlugin` to define a plugin. A plugin has an ID and a `register` function. Inside `register`, the plugin declares its initialization steps and the dependencies it requires.

Minimal example:

~~~ts
// src/plugin.ts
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
        logger.info('Release Insights backend is starting');
      },
    });
  },
});
~~~

Export the plugin factory as default:

~~~ts
// src/index.ts
export { releaseInsightsPlugin as default } from './plugin';
~~~

When installed into a backend, the plugin is initialized during `backend.start()`. Creating the factory does not start the plugin by itself, nor does it expose any endpoints until the plugin is registered in a backend instance.

## 6. Dependency Injection and Core Services

In the legacy system, a backend typically built a `PluginEnvironment` manually and passed logger, config, database, discovery, and other dependencies into each plugin. The new backend system uses **dependency injection**: a plugin declares the service references it needs in `deps`; the framework instantiates the services and passes those instances into `init`.

Examples of common core services:

| Core service | Purpose |
| --- | --- |
| `coreServices.logger` | Plugin-scoped logging |
| `coreServices.rootConfig` | Reading Backstage configuration |
| `coreServices.httpRouter` | Registering HTTP routes for the plugin |
| `coreServices.database` | Accessing the plugin's dedicated database |
| `coreServices.cache` | Storing cached data |
| `coreServices.discovery` | Resolving base URLs of other backend plugins |
| `coreServices.auth` | Verifying tokens and issuing service-to-service tokens |
| `coreServices.httpAuth` | Extracting verified credentials from HTTP requests |
| `coreServices.userInfo` | Reading user entity references and ownership refs |
| `coreServices.scheduler` | Registering scheduled tasks |

Declare only the dependencies that the plugin actually uses. This makes dependencies explicit, lets the framework validate initialization order, and makes it easy to replace services with mocks in tests.

### 6.1. Plugin-Scoped and Root-Scoped Services

Service references have scopes. A `plugin`-scoped service is typically created individually for each plugin; a `root`-scoped service is shared across a backend instance. For example, logger and HTTP router usually carry plugin context, while certain foundational services are shared at the backend level.

A plugin should not create its own logger, database connection, or config loader when a core service already provides that capability. Using standard services keeps plugin behavior consistent and makes implementations easy to swap when needed.

### 6.2. Reading Configuration

Declare `coreServices.rootConfig` to read configuration:

~~~ts
deps: {
  config: coreServices.rootConfig,
  logger: coreServices.logger,
},
async init({ config, logger }) {
  const endpoint = config.getString('release-insights.endpoint');
  const timeoutMs = config.getOptionalNumber(
    'releaseInsights.timeoutMs',
  ) ?? 5000;

  logger.info('Release Insights endpoint configured: ' + endpoint);
  logger.debug('Request timeout: ' + timeoutMs);
}
~~~

Configuration example:

~~~yaml
release-insights:
  endpoint: https://releases.example.internal
  timeoutMs: 5000
~~~

Place configuration under a dedicated key matching the plugin ID or package convention. If the plugin is published for multiple organizations to use, define a config schema for the required keys, specify data types, and mark which keys are mandatory. Do not log secrets; credentials should be provided through a secret manager or the environment's secure configuration mechanism.

## 7. Creating an HTTP Router and Registering Endpoints

A backend plugin typically exposes a REST API. Use the HTTP router service to register an Express router:

~~~ts
// src/plugin.ts
import { Router } from 'express';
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
        httpRouter: coreServices.httpRouter,
        config: coreServices.rootConfig,
      },
      async init({ logger, httpRouter, config }) {
        const router = Router();

        router.get('/health', (_req, res) => {
          res.status(200).json({ status: 'ok' });
        });

        router.get('/releases', async (_req, res) => {
          try {
            const endpoint = config.getString('release-insights.endpoint');

            // Call the internal client here to fetch release data.
            // Return an illustrative payload as an example.
            const result = {
              source: endpoint,
              items: [],
            };

            res.status(200).json(result);
          } catch (error) {
            logger.error('Failed to load release data', error as Error);
            res.status(500).json({ error: 'Unable to load release data' });
          }
        });

        httpRouter.use(router);
      },
    });
  },
});
~~~

With plugin ID `release-insights`, the HTTP router service automatically attaches the prefix:

~~~text
/api/release-insights
~~~

Therefore, the two routes in the example have the URLs:

~~~text
GET /api/release-insights/health
GET /api/release-insights/releases
~~~

Do not prepend the `/api/release-insights` prefix again inside the Express router; doing so creates a duplicated path. Routes should describe only the path segment after the plugin prefix.

### 7.1. Separating the Router and Business Logic

In a larger plugin, avoid placing all logic inside `plugin.ts`. You can split it into:

~~~text
src/
├── plugin.ts
├── index.ts
├── service/
│   ├── ReleaseClient.ts
│   └── ReleaseService.ts
└── router/
    └── createRouter.ts
~~~

The router is responsible for accepting requests, validating input, calling the service, and building responses. The service executes business logic and calls external systems. The API client handles HTTP communication, timeouts, authentication, and response transformation.

This design makes it possible to unit test business logic without starting the entire backend, while testing the router separately over HTTP.

## 8. Authentication and Endpoint Protection

Backstage's backend HTTP router requires authenticated requests by default. The default policy accepts service credentials and user credentials, and rejects limited access tokens. The framework handles verification before the request reaches the handler.

Therefore:

- Do not manually parse Bearer tokens in every route unless there is a special requirement.
- Do not log tokens, cookies, or authorization headers.
- Do not leave endpoints public in production just to test with curl.
- Do not confuse authentication with authorization: a valid token does not mean the user is allowed to read all data.

### 8.1. Open a Public Health Endpoint Only When Necessary

If infrastructure health probes need to call an endpoint without a Backstage token, you can allow unauthenticated access on that exact health route:

~~~ts
httpRouter.addAuthPolicy({
  path: '/health',
  allow: 'unauthenticated',
});
~~~

The path in the policy is relative to the plugin's router. Apply this policy only to endpoints that return no sensitive data and perform no business actions. Do not enable public access for the releases route or other APIs.

### 8.2. Reading Credentials and User Identity

When business logic needs to know whether a request came from a user or a service, inject `coreServices.httpAuth`. The framework has already verified the credentials; the plugin can retrieve them from the request:

~~~ts
const credentials = await httpAuth.credentials(req, {
  allow: ['user'],
});
~~~

The `allow: ['user']` option restricts the route to user credentials. If an endpoint accepts both user and service credentials, omit this restriction. When you need the user entity reference or the list of entities owned by the user, use `coreServices.userInfo` with the verified credentials.

Retrieve identity only when the business logic genuinely needs it. For many endpoints, letting the HTTP router enforce default authentication is sufficient.

### 8.3. Calling Another Plugin on Behalf of the Caller

When a plugin calls another Backstage plugin on behalf of a user, forward credentials using the service-to-service auth model:

1. Extract verified credentials from the request using `httpAuth.credentials(req)`.
2. Call `auth.getPluginRequestToken` with `onBehalfOf` set to those credentials and `targetPluginId` set to the target plugin.
3. Use the issued token to call the target plugin's API.

Skeleton example:

~~~ts
const credentials = await httpAuth.credentials(req);
const { token } = await auth.getPluginRequestToken({
  onBehalfOf: credentials,
  targetPluginId: 'catalog',
});
~~~

Do not generate an unattached service token when the request must respect the user's permissions. Forwarding credentials allows the target plugin to perform authorization checks in the proper context.

## 9. Registering a Plugin in a Backend Instance

Once the package has a default export, add the package as a dependency of the backend workspace:

~~~sh
yarn --cwd packages/backend add @internal/plugin-release-insights-backend@^0.1.0
~~~

Then register the plugin in `packages/backend/src/index.ts`:

~~~ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-app-backend'));
backend.add(import('@backstage/plugin-catalog-backend'));
backend.add(import('@internal/plugin-release-insights-backend'));

backend.start();
~~~

`backend.add` accepts a feature reference or a dynamic import. Using a dynamic import against the package entry point is the standard way to install plugins in a monorepo. The package must export the plugin factory as default; otherwise, the backend cannot load the feature via this convention.

### 9.1. What Happens When Calling backend.start()?

Creating a backend instance and calling `backend.add` only registers features. Actual initialization runs when `backend.start()` is called:

1. The backend resolves plugins, modules, and service factories.
2. The framework validates the dependency graph and detects conflicts or circular dependencies.
3. Required services are instantiated.
4. Modules extending a plugin are initialized before the target plugin.
5. Plugins run their init handlers and register routes or resources.
6. The backend begins serving requests once startup completes.

The startup result contains initialization status and timing per plugin/module. If startup fails, the error includes result details to identify which feature failed to start.

### 9.2. Single Backend or Multiple Backends?

For a small portal or early stage, you can install plugins in a single backend instance. When you need to scale or isolate permissions and resources, you can split backends by functional group:

- A Catalog backend serving entity ingestion and queries.
- A Scaffolder backend running repository creation or deployment tasks.
- An Integration backend connecting to systems with sensitive credentials.

Because plugins communicate over HTTP, they can be deployed in separate backend instances. When splitting deployments, verify discovery, base URLs, service-to-service authentication, network policies, databases, and monitoring.

## 10. Extending a Plugin with Backend Modules and Extension Points

If you only need to configure an endpoint, timeout, or feature flag, static config is usually enough. If you want other plugins or modules to contribute structured behavior, provide an **extension point**.

For example, Catalog lets modules register entity providers or processors through extension points. Scaffolder lets modules add custom actions. An internal plugin can define an extension point to accept providers or strategies without modifying core code.

### 10.1. Extension Points Are Extensibility Contracts

An extension point consists of an interface and a reference created with `createExtensionPoint`. The plugin registers its implementation via `env.registerExtensionPoint`; a module injects that reference and calls the methods published by the plugin.

Design principles:

- Export the extension point from the plugin's library/node package so modules do not have to import the plugin implementation package directly.
- Assign a unique and stable ID to the extension point.
- Keep the interface small and focused on a single capability.
- Validate against duplicate registrations and invalid inputs.
- Expose only APIs that the plugin genuinely intends to support long term.

### 10.2. Creating a Module

Create the package with:

~~~sh
yarn new
~~~

Select the `backend-module` template. The package looks like:

~~~text
plugins/
└── catalog-backend-module-release-provider/
~~~

The module declares its target plugin and module ID:

~~~ts
import { createBackendModule } from '@backstage/backend-plugin-api';
import { catalogProcessingExtensionPoint } from '@backstage/plugin-catalog-node';
import { ReleaseEntityProcessor } from './ReleaseEntityProcessor';

export const releaseProviderModule = createBackendModule({
  pluginId: 'catalog',
  moduleId: 'release-provider',
  register(env) {
    env.registerInit({
      deps: {
        catalog: catalogProcessingExtensionPoint,
      },
      async init({ catalog }) {
        catalog.addProcessor(new ReleaseEntityProcessor());
      },
    });
  },
});
~~~

In this example, the module extends Catalog and uses the extension point published by `@backstage/plugin-catalog-node`. The module does not import `@backstage/plugin-catalog-backend` directly.

The backend system initializes modules before the target plugin. As a result, when Catalog runs init, the processor has already been registered by the module and can be used during entity processing.

Register both the target plugin and the module in the same backend:

~~~ts
backend.add(import('@backstage/plugin-catalog-backend'));
backend.add(import('@internal/plugin-catalog-backend-module-release-provider'));
~~~

A module only makes sense when the target plugin is also present in the backend instance. Each module targets only one plugin, though it can use multiple extension points from that same plugin.

## 11. Databases and Shared Resources

If a plugin needs to persist state, inject `coreServices.database`. The database service provides a plugin-scoped database connection and supports the database environments configured in Backstage.

Some principles:

- Do not share tables with other plugins.
- Prefix table names by package/plugin to avoid collisions.
- Write idempotent and clearly ordered migrations.
- Use transactions when an operation updates multiple records.
- Do not store raw secrets if a secret manager or dedicated credential system can be used.
- Close resources created by the plugin on backend shutdown; use the lifecycle service when cleanup needs to tie into the lifecycle.

For a module with its own migrations, the module shares the target plugin's logical database. Therefore, table names and the migration state table need a distinct prefix to avoid colliding with the plugin's migrations.

You do not need a separate database server for every plugin. Decisions to isolate databases should be based on isolation requirements, load, data sensitivity, and backup/restore procedures.

## 12. Testing Backend Plugins

Backstage provides the `@backstage/backend-test-utils` package to run plugins in a test harness with mocked core services.

### 12.1. Testing HTTP Endpoints with startTestBackend

Example:

~~~ts
import { mockServices, startTestBackend } from '@backstage/backend-test-utils';
import request from 'supertest';
import { releaseInsightsPlugin } from './plugin';

describe('releaseInsightsPlugin', () => {
  it('serves release data endpoint', async () => {
    const fakeConfig = {
      'release-insights': {
        endpoint: 'https://releases.example.test',
      },
    };

    const { server } = await startTestBackend({
      features: [
        releaseInsightsPlugin(),
        mockServices.rootConfig.factory({ data: fakeConfig }),
      ],
    });

    const response = await request(server)
      .get('/api/release-insights/releases');

    expect(response.status).toBe(200);
    expect(response.body.items).toEqual([]);
  });
});
~~~

This is an illustrative skeleton using the test backend harness and default mock services. If the plugin restricts an endpoint to a specific credential type, configure the mock auth service or corresponding fixture and test unauthorized cases as well.

### 12.2. Mocking Core Services

`mockServices` provides factories/mocks for many core services such as logger, root config, URL reader, database, auth, discovery, and scheduler. Use mocks to:

- Provide test configuration.
- Verify the plugin logs in expected situations.
- Check that the plugin calls URL reader or discovery with the right arguments.
- Simulate database or service failures.
- Replace external dependencies with controlled implementations.

### 12.3. Testing HTTP Clients with MSW

If a plugin calls external APIs, use `msw` to intercept real HTTP requests and return mocked responses. This tests the client, URLs, headers, auth, and error handling without depending on production services.

Do not let tests send real requests to the Internet or internal systems. Configure test hooks so requests that do not match a mock rule are rejected.

### 12.4. Testing Databases

`TestDatabases` in backend test utils supports running tests against real databases via Testcontainers. You can verify migrations, queries, and transactions on the databases the plugin claims to support. Local tests can use SQLite for speed; CI can additionally test PostgreSQL/MySQL if those are supported databases.

### 12.5. Test Cases to Include

- Successful endpoints and response schemas.
- Requests with missing or invalid inputs.
- Invalid or unauthorized user/service credentials.
- Upstream timeouts, 4xx, 5xx, and rate limits.
- Missing or mistyped required config keys.
- Database migrations and transaction rollbacks.
- Duplicate registrations or dependency startup failures.
- Shutdown cleanup if the plugin creates background resources.

## 13. Running the Plugin in Development

Modern backend plugin templates may include a dedicated development backend in the `dev` directory. For example:

~~~ts
// dev/index.ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();
backend.add(import('../src'));
backend.start();
~~~

The development backend is a minimal backend instance to run the plugin standalone during development. It can use default service factories; if fake data is needed, register appropriate mock service factories.

From the plugin package directory, run the start command provided by the template:

~~~sh
yarn start
~~~

Verify endpoints according to the plugin ID and registered routes, for example:

~~~sh
curl http://localhost:7007/api/release-insights/health
~~~

If a route requires authentication, send valid credentials. Only endpoints explicitly opened via an auth policy can be called without a token.

## 14. Migrating from the Legacy Backend System

Backstage recommends migrating plugins and deployments to the new backend system. However, you can split migration into two parts:

1. **Migrate the backend instance:** replace plugin wiring and dependencies in `packages/backend`.
2. **Migrate individual plugins:** convert plugins from legacy routers/options and `PluginEnvironment` to `createBackendPlugin`, core services, and extension points.

These two tasks do not have to be completed at the same time.

### 14.1. Using legacyPlugin as a Temporary Bridge

While migrating the backend instance, a legacy plugin can be attached using the helper:

~~~ts
import { createBackend } from '@backstage/backend-defaults';
import { legacyPlugin } from '@backstage/backend-common';

const backend = createBackend();
backend.add(legacyPlugin('todo', import('./plugins/todo')));
backend.start();
~~~

`legacyPlugin` adapts legacy dependencies and registers the router into the new backend system. It is a transitional bridge, not the target architecture for new plugins.

### 14.2. Converting a Legacy Plugin to createBackendPlugin

When migrating a plugin:

1. Identify dependencies currently received through `PluginEnvironment`.
2. Map each dependency to a core service or custom service reference.
3. Move initialization logic into `register` and `env.registerInit`.
4. Register routes via `coreServices.httpRouter`.
5. Migrate auth/token handling to `auth`, `httpAuth`, and `userInfo` where appropriate.
6. Extract extension points if modules need to extend the plugin.
7. Update tests and the dev backend.
8. Deprecate legacy exports after adopters have had time to transition.

`@backstage/backend-common` has been deprecated during the transition to the new backend system. For new plugins, do not start with legacy `createPlugin`, `PluginEnvironment`, or manual dependency wiring.

## 15. Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Backend starts but plugin has no routes | Plugin was not added to backend or package has no default plugin export | Check dependencies, entry point, and `backend.add` |
| Error finding plugin package | Package not installed in backend workspace or wrong package name | Check package.json and install the dependency |
| Conflicting plugin IDs | Two plugins use the same ID | Assign a unique ID matching the package naming convention |
| Dependency not injected | Missing service reference in `deps` or wrong reference imported | Declare the dependency in registerInit |
| Startup reports circular dependency | Features have a dependency cycle | Split responsibilities or replace direct dependency with HTTP/API |
| Route returns 401 | Request lacks valid credentials | Use the Backstage auth flow and verify the token |
| Route returns 403 | User/service lacks business permission | Check authorization and permission policy |
| Health probe returns 401 | Health route still uses default auth | Open auth policy only for the health path if policy permits |
| Config key not found | app-config is missing the key or using the wrong key path | Check config schema and plugin config prefix |
| External API times out | Network, DNS, or client timeout | Check connectivity, timeout, and retry policy |
| Endpoint test fails to start | Missing mock service or feature dependency | Add the mockServices factory |
| Test accidentally calls real API | HTTP request not intercepted | Use MSW and reject unmatched requests |
| Module does not run | Target plugin not installed or wrong moduleId/extension point | Install module in the same backend as the plugin and verify contract |
| Migration table conflict | Table/migration state table names are not namespaced | Use a distinct prefix per package/plugin |

### Diagnostic Procedure

1. Confirm the package exists in the workspace and the dependency is installed.
2. Check the default export of the plugin package.
3. Verify the plugin is registered with `backend.add`.
4. Read the backend startup result to identify which feature failed.
5. Inspect dependency injection and configuration.
6. Call the exact URL with the `/api/<pluginId>` prefix.
7. Check auth policy, credentials, and authorization.
8. Review plugin logs and errors from external systems.
9. Reproduce with `startTestBackend` before investigating production.

## 16. Hands-on Exercise

**Scenario:** DEVOPS_BACKSTAGE needs a backend plugin named `release-insights` to read release information from an internal CI/CD API and display a list of deployments per service.

**Requirements:**

1. Create the package using `yarn new` with the backend-plugin template.
2. Set the package name and plugin ID according to convention.
3. Create the plugin using `createBackendPlugin`.
4. Inject logger, rootConfig, and httpRouter.
5. Read the endpoint and timeout from app-config.
6. Create a GET `/releases` route and return JSON matching the response contract.
7. Protect the route with default authentication.
8. If a public health probe is needed, open only the `/health` route.
9. Add the plugin to `packages/backend/src/index.ts` via `backend.add(import(...))`.
10. Verify the URL `/api/release-insights/releases`.
11. Write tests using `startTestBackend`, `mockServices`, and `supertest`.
12. Mock the CI/CD API with MSW; test timeout, 401, 403, and 5xx.
13. Add a Catalog module to enrich release metadata if a suitable extension point exists.
14. Write a README describing config, API, auth, tests, and how to run locally.

**Completion criteria:** The plugin initializes in the backend instance; endpoints work with valid credentials; config is injected properly; upstream errors do not leak secrets; tests do not call real systems; and the module extends the plugin via an extension point without depending on private implementations.

## 17. Production Readiness Checklist

- [ ] The plugin has a unique package name and plugin ID.
- [ ] The plugin is created with `createBackendPlugin`.
- [ ] The entry point exports the default plugin factory.
- [ ] Only necessary core services are injected.
- [ ] Config has a schema, required values, and sensible defaults.
- [ ] HTTP routes are registered via `coreServices.httpRouter`.
- [ ] Routes do not duplicate the `/api/<pluginId>` prefix.
- [ ] Default authentication is kept for business APIs.
- [ ] Authorization is checked when endpoints access user/team-scoped data.
- [ ] Public health endpoints, if any, open only the exact path and return no sensitive data.
- [ ] Tokens and secrets never appear in logs or responses.
- [ ] Outbound HTTP clients enforce timeouts and error handling.
- [ ] Database tables/migrations have distinct prefixes.
- [ ] Modules are installed alongside the target plugin and use public extension points.
- [ ] Tests use startTestBackend, mockServices, and supertest.
- [ ] Remote HTTP calls are mocked with MSW.
- [ ] Startup result, logs, health, and shutdown behavior are verified.
- [ ] Deployment, configuration, monitoring, and rollback instructions are documented.

## 18. Key Takeaways

A backend instance is the unit of deployment; a backend plugin provides server-side capabilities; a module extends a plugin via an extension point; and core services provide logger, config, database, HTTP router, and authentication. To build a new plugin, scaffold the package with the Backstage CLI, define `createBackendPlugin`, declare dependencies in `registerInit`, register routes via `coreServices.httpRouter`, and export the plugin factory as default. Add the package to a backend instance with `backend.add(import(...))` and call `backend.start()` so the framework resolves dependencies and initializes features. Keep default authentication enabled, test with the backend test harness, and use the legacy adapter only as a bridge when migrating old plugins. This provides the foundation for DEVOPS_BACKSTAGE to build structured, testable, and operable internal integrations.

## References

- [Backstage — Backend System](https://backstage.io/docs/backend-system/)
- [Backstage — Backend Instances](https://backstage.io/docs/backend-system/architecture/backends/)
- [Backstage — Building Backend Plugins and Modules](https://backstage.io/docs/backend-system/building-plugins-and-modules/)
- [Backstage — Backend Plugin Extension Points](https://backstage.io/docs/backend-system/architecture/extension-points/)
- [Backstage — HTTP Router Service](https://backstage.io/docs/backend-system/core-services/http-router/)
- [Backstage — HTTP Auth Service](https://backstage.io/docs/backend-system/core-services/http-auth/)
- [Backstage — Root Config Service](https://backstage.io/docs/backend-system/core-services/root-config/)
- [Backstage — Testing Backend Plugins and Modules](https://backstage.io/docs/backend-system/building-plugins-and-modules/testing/)
- [Backstage — Migrating your Backend to the New Backend System](https://backstage.io/docs/backend-system/building-backends/migrating/)
- [Backstage — Migrating your Backend Plugin to the New Backend System](https://backstage.io/docs/backend-system/building-plugins-and-modules/migrating/)
