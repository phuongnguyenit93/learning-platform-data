# Managing Configuration, Testing, and Compatibility of Extensions

## 1. Lesson Objectives

Backend extensions enable organizations to add behavior to a backend plugin without modifying the original plugin's source code. In the New Backend System, extensibility is primarily realized through **backend modules** and **extension points**. A plugin publishes customizable points; a module is installed alongside the target plugin, registers implementations or additional components, and the plugin consumes them during initialization.

When extending a plugin, successful registration is only the first step. A module needs clear configuration, testing within the proper backend context, and ongoing compatibility with the plugin version it extends. An extension point is a public API between the plugin and its modules; changes to interfaces, IDs, initialization order, or service dependencies can break external modules.

This lesson belongs to the **Backend Extensions** chapter of the **DEVOPS_BACKSTAGE** module. The module builds a Developer Portal with Software Catalog, ownership metadata, Software Templates, and TechDocs; backend extensions add entity providers, processors, Scaffolder actions, and DevOps integrations without bloating core plugins. After this lesson, you will be able to:

- Distinguish static configuration, plugin options, service dependencies, and extension points.
- Design extension points with small interfaces, stable IDs, and room to evolve.
- Register extension points in backend plugins and supply implementations from modules.
- Understand the lifecycle: modules initialize before their target plugin.
- Read configuration with the RootConfig service and declare config schemas in packages.
- Scope secrets and environment-specific configuration properly.
- Validate configuration with the Backstage CLI.
- Test plugins/modules with the backend test harness, mock services, and HTTP assertions.
- Test external HTTP dependencies and database migrations.
- Manage versions, peer dependencies, deprecations, and breaking changes.
- Diagnose startup failures, ID collisions, misconfigurations, and incompatibilities.
- Establish a safe release workflow for plugins and modules.

## 2. Backend Extension Model

### 2.1. Plugins, modules, and extension points

A **backend plugin** delivers core functionality and owns its lifecycle, service scope, APIs, and data. A **backend module** adds features or modifies the behavior of a single target plugin through extension points published by that plugin.

An extension point is a reference paired with a TypeScript-defined interface. The plugin registers the extension point implementation inside its `register` callback; modules declare the extension point as a dependency and call the methods exposed by the interface.

| Component | Responsibility | Example |
| --- | --- | --- |
| Backend plugin | Provides core APIs and behavior | Catalog backend |
| Extension point | Exposes contract for extension modules | Catalog processing extension point |
| Backend module | Registers additional components | Module adding a Catalog processor |
| Backend service | Provides shared functionality via dependency injection | Logger, rootConfig, database |
| Backend instance | Assembles plugins, modules, and services for deployment | packages/backend |

A module must be installed in the same backend instance as the plugin it extends and targets only one plugin. A module can depend on multiple extension points of that plugin and on services used by that plugin. Backend plugins remain independent and communicate with each other over network APIs; extension points are an extension mechanism within the target plugin's boundary.

### 2.2. Initialization flow

At backend startup, target modules initialize before the plugin they extend. The backend waits for module init functions to complete so the extension point collects all providers, processors, or actions before the plugin runs its own initialization.

```mermaid
sequenceDiagram
    participant B as Backend instance
    participant M as Backend module
    participant E as Extension point
    participant P as Target plugin
    B->>M: Initialize module
    M->>E: Register provider / processor / action
    E-->>M: Registration complete
    M-->>B: init resolved
    B->>P: Initialize target plugin
    P->>E: Read registered extensions
    E-->>P: List of extensions
    P-->>B: Initialization complete
```

Once a module's init resolves, the module can no longer call the extension point to register additional extensions. Therefore, complete all registrations during initialization. If an extension needs network connections or database access, design an explicit lifecycle and handle errors so the backend knows which module encountered a problem.

### 2.3. When to use configuration vs. extension points

Not every customization requires a backend module.

| Requirement | Suitable mechanism |
| --- | --- |
| Changing an endpoint per environment | Static configuration |
| Adjusting timeouts or retry counts | Static configuration |
| Toggling a simple feature | Configuration or plugin option |
| Adding a new processor, provider, or action | Extension point and backend module |
| Swapping a default implementation for another | Setter/override-style extension point |
| Replacing a service shared across multiple plugins | Custom service implementation |
| Calling another backend plugin | Network API via Discovery/Auth, not an extension point |

Static configuration suits values that vary across deployment environments. Extension points suit structured behavior involving code and lifecycle management. Plugin options suit cases where the backend integrator passes code-level values when registering the feature; do not use them as a substitute for operational configuration that must vary between staging and production.

## 3. Designing Maintainable Extension Points

### 3.1. Defining the interface and reference

Example of a Service Health plugin allowing modules to register status providers:

```ts
import { createExtensionPoint } from '@backstage/backend-plugin-api';

export interface HealthProvider {
  id: string;
  getStatus(entityRef: string): Promise<{
    status: 'healthy' | 'degraded' | 'unknown';
    checkedAt: string;
  }>;
}

export interface HealthProvidersExtensionPoint {
  addProvider(provider: HealthProvider): void;
}

export const healthProvidersExtensionPoint =
  createExtensionPoint<HealthProvidersExtensionPoint>({
    id: 'service-health.providers',
  });
```

The interface exposes only what modules need to implement. A plugin should not expose database handles, private classes, or entire internal implementations through an extension point. Prefer small contracts with typed payloads and methods scoped to a specific goal.

### 3.2. Registering the extension point in the plugin

The plugin provides the extension point's implementation inside register. A Map helps detect duplicate IDs and holds the provider list for the init phase:

```ts
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';
import {
  healthProvidersExtensionPoint,
  type HealthProvider,
} from '@internal/plugin-service-health-node';
import { Router } from 'express';

export const serviceHealthPlugin = createBackendPlugin({
  pluginId: 'service-health',
  register(env) {
    const providers = new Map<string, HealthProvider>();

    env.registerExtensionPoint(healthProvidersExtensionPoint, {
      addProvider(provider) {
        if (providers.has(provider.id)) {
          throw new Error(
            'Health provider ' + provider.id + ' is already registered',
          );
        }

        providers.set(provider.id, provider);
      },
    });

    env.registerInit({
      deps: {
        httpRouter: coreServices.httpRouter,
        logger: coreServices.logger,
      },
      async init({ httpRouter, logger }) {
        const router = Router();

        router.get('/providers', (_req, res) => {
          res.json([...providers.keys()]);
        });

        httpRouter.use(router);
        logger.info(
          'Registered ' + providers.size + ' health provider(s)',
        );
      },
    });
  },
});

export default serviceHealthPlugin;
```

In real packages, types and extension points should be exported from a node library package so modules can import the contract without depending directly on the backend plugin implementation. For example, @internal/plugin-service-health-node contains interfaces and references; @internal/plugin-service-health-backend contains the plugin.

### 3.3. Writing a module consuming the extension point

The module declares the target plugin and its module ID. In deps, it receives the extension point along with needed services:

```ts
import {
  coreServices,
  createBackendModule,
} from '@backstage/backend-plugin-api';
import {
  healthProvidersExtensionPoint,
  type HealthProvider,
} from '@internal/plugin-service-health-node';

const prometheusProvider: HealthProvider = {
  id: 'prometheus',
  async getStatus(entityRef) {
    // Call Prometheus adapter and normalize result.
    return {
      status: 'healthy',
      checkedAt: new Date().toISOString(),
    };
  },
};

export const prometheusHealthModule = createBackendModule({
  pluginId: 'service-health',
  moduleId: 'prometheus-provider',
  register(env) {
    env.registerInit({
      deps: {
        healthProviders: healthProvidersExtensionPoint,
        logger: coreServices.logger,
      },
      async init({ healthProviders, logger }) {
        healthProviders.addProvider(prometheusProvider);
        logger.info('Prometheus health provider registered');
      },
    });
  },
});

export default prometheusHealthModule;
```

The module imports the extension point from the target plugin's node package rather than directly importing the backend plugin package. This avoids unnecessary dependencies and duplicate plugin package risks. The module exports its instance as the default export so the backend can load the package via dynamic import.

Install and register the plugin and module in the backend:

```ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@internal/plugin-service-health-backend'));
backend.add(import('@internal/plugin-service-health-backend-module-prometheus'));

backend.start();
```

If the module is not added to the backend, the extension point receives no provider. If the module is added without the target plugin in the same backend instance, the module has no target to extend.

### 3.4. Conflict checks and registration rules

The plugin must define what happens when two modules register the same ID. It can reject duplicate IDs as shown above, or define explicit precedence rules if business logic truly requires it. Never silently overwrite a provider, as doing so makes outcomes depend on module installation order.

For extension points permitting only a single implementation, use a set... method and throw an error if a second module tries to register. For list-based extension points, use add... and enforce ID uniqueness. Choose these semantics upfront so module authors know what is allowed.

## 4. Managing Service Dependencies and Lifecycle

### 4.1. Explicit dependency declarations

The Backend System uses dependency injection. A plugin or module receives only the services declared in deps. Common services include:

- coreServices.logger: plugin-contextualized logging.
- coreServices.rootConfig: reading Backstage configuration.
- coreServices.database: scoped database access.
- coreServices.httpRouter: registering HTTP handlers.
- coreServices.scheduler: creating scheduled tasks.
- coreServices.auth and coreServices.httpAuth: handling credentials.
- coreServices.discovery: resolving addresses of other plugins.

Never rely on global singletons to access services. Declaring dependencies lets the framework manage lifecycles, tests swap in mocks, and backend integrators supply alternate implementations.

### 4.2. Module service scope

A module can use its own services and services scoped to the target plugin. Plugin-scoped services received by a module are the exact same instances that the target plugin receives afterward. This matters for logger, router, database, and other plugin-stateful services.

A module does not receive separate service implementations simply because it has a moduleId. If a module needs isolated state, manage that state inside the module's implementation or use namespaced storage.

### 4.3. Modules must register extensions only during init

All modules extending a plugin must finish init before the target plugin begins init. Never use timers, background callbacks, or post-init async tasks to register with an extension point. When background work is required, a module can register a scheduler task during init; that task executes business work after startup without mutating the extension point list.

### 4.4. Rules for module HTTP handlers

A module can register HTTP handlers via the target plugin's router service. To avoid route collisions with the plugin or other modules, use a dedicated namespace by convention:

```text
/api/<plugin-id>/modules/<module-id>/v1/<resource>
```

Example:

```text
/api/service-health/modules/prometheus-provider/v1/health
```

Exact paths depend on how the plugin mounts its router. Keep a distinct module prefix, version the API, and avoid registering generic routes like /config or /health if the target plugin already owns them.

### 4.5. Database migrations and table names

A module may require its own tables or migrations. Because the module shares the target plugin's logical database instance, avoid schema collisions. Prefix table names with the package/module identifier, for example:

```text
plugin_service_health_prometheus_provider__checks
plugin_service_health_prometheus_provider__snapshots
```

Migrations must be ordered, safely repeatable per the migration framework, and backed by a rollback or forward-fix strategy. Never rely on package installation order to assume migrations have run before a module queries its tables.

## 5. Managing Plugin and Module Configuration

### 5.1. Choosing static configuration for per-environment values

Static configuration suits endpoints, timeouts, feature toggles, schedules, or parameters that differ across development, staging, and production. Do not expose config keys for every code-level option; programmatic choices are often better handled via TypeScript APIs or plugin options.

Example app-config.yaml:

```yaml
serviceHealth:
  baseUrl: https://metrics.internal.example
  timeoutSeconds: 5
  refreshIntervalSeconds: 60
  token: $SERVICE_HEALTH_TOKEN
```

Use camelCase keys under a meaningful namespace, and prefer objects over arrays when individual fields need overriding across multiple config files. Avoid creating unnecessary top-level keys.

### 5.2. Reading configuration via the RootConfig service

The plugin declares coreServices.rootConfig in deps and reads from its namespace:

```ts
env.registerInit({
  deps: {
    config: coreServices.rootConfig,
    logger: coreServices.logger,
  },
  async init({ config, logger }) {
    const serviceConfig = config.getConfig('serviceHealth');
    const baseUrl = serviceConfig.getString('baseUrl');
    const timeoutSeconds =
      serviceConfig.getOptionalNumber('timeoutSeconds') ?? 5;

    logger.info(
      'Service Health configured with timeout ' + timeoutSeconds + 's',
    );

    // Create client using baseUrl and timeoutSeconds.
  },
});
```

Use getString, getNumber, getBoolean, and getConfig for required fields, and getOptional... methods for optional fields. Never use fallback defaults to hide missing required settings such as endpoints or credentials.

Modules can also inject coreServices.rootConfig to enable/disable associated extensions. If a module bundles multiple unrelated features, split them into separate module packages instead of building one large module with complex conditional config branches.

### 5.3. Declaring config schemas in packages

Each package can contribute a config schema to Backstage's unified schema. The schema is declared via the configSchema field in package.json; the schema file must also be included in the files array so it is packaged when published.

Example package.json:

```json
{
  "files": [
    "dist",
    "config.d.ts"
  ],
  "configSchema": "config.d.ts"
}
```

Example config.d.ts:

```ts
export interface Config {
  serviceHealth: {
    baseUrl: string;
    timeoutSeconds?: number;
    refreshIntervalSeconds?: number;

    /**
     * Backend-only credential; must never be exposed to the frontend.
     * @visibility secret
     */
    token?: string;
  };
}
```

TypeScript schemas use a Config interface. Schemas can also be written as JSON Schema in .json files or TypeScript .d.ts files. Schemas across packages and dependencies are merged to validate application configuration.

### 5.4. Visibility and secrets

Visibility levels in config schemas include:

| Value | Meaning |
| --- | --- |
| frontend | Readable from both frontend and backend |
| backend | Backend only (default) |
| secret | Backend only and handled with extra caution in contexts such as logging |

Use @visibility secret for credentials and @deepVisibility secret for objects containing multiple sensitive fields. Visibility is not a secret manager. Production credentials should still reside in a secret store or runtime environment variables with restricted access and scheduled rotation.

Never put tokens, private keys, or passwords in frontend configuration. Never log entire config objects when debugging.

### 5.5. Validating configuration

Use the Backstage CLI to validate configuration against the merged schema:

```bash
yarn backstage-cli config:check --strict \
  --config app-config.yaml \
  --config app-config.production.yaml
```

If CI lacks production secrets and must preserve environment variable placeholders, use --lax as appropriate for the pipeline. Use config:print --frontend to inspect which configuration keys are exposed to the frontend:

```bash
yarn backstage-cli config:print --frontend \
  --config app-config.yaml
```

Schema violations should be caught in CI prior to deployment. Never wait until production backend startup to discover missing fields or wrong data types.

## 6. Testing Plugins and Modules

### 6.1. Testing layers

| Test layer | Goal | Suitable tool |
| --- | --- | --- |
| Unit test | Verify provider, processor, and validator logic | Jest/Vitest per repo with mocked dependencies |
| Extension point test | Verify module registers the right extension | Backend test harness |
| Plugin integration test | Verify APIs, routers, auth, and service wiring | startTestBackend + Supertest |
| Config test | Verify schemas and config values | backstage-cli config:check |
| External HTTP test | Verify requests/responses to external systems | MSW |
| Database test | Verify migrations and queries on supported engines | TestDatabases |
| Service factory test | Verify custom services in a controlled context | ServiceFactoryTester |

Do not test module classes solely in isolation. Include at least one integration test installing both the module and target plugin in the same backend harness to confirm the extension point wires properly.

### 6.2. Using startTestBackend and Supertest

@backstage/backend-test-utils provides startTestBackend to boot a backend test harness with mock services. The harness accepts a list of features, including plugins and modules. The returned server can be exercised with Supertest.

Example verifying that a module registers its provider into the plugin:

```ts
import { startTestBackend } from '@backstage/backend-test-utils';
import request from 'supertest';
import { serviceHealthPlugin } from './plugin';
import { prometheusHealthModule } from './module';

describe('service-health backend extensions', () => {
  it('registers the Prometheus provider', async () => {
    const { server } = await startTestBackend({
      features: [
        serviceHealthPlugin,
        prometheusHealthModule,
      ],
    });

    const response = await request(server)
      .get('/api/service-health/providers');

    expect(response.status).toBe(200);
    expect(response.body).toContain('prometheus');
  });
});
```

This test validates both lifecycle and contract: the module initializes, calls the extension point, the plugin reads the registered provider, and the HTTP route returns the expected result. Without the module in features, the provider does not appear.

### 6.3. Mocking services and configuration

Use mockServices to substitute core services in tests. You can build fake services, spy on methods with Jest mocks, or supply service factories to the backend harness.

Example passing mock configuration:

```ts
import {
  mockServices,
  startTestBackend,
} from '@backstage/backend-test-utils';

const fakeConfig = {
  serviceHealth: {
    baseUrl: 'https://metrics.test',
    timeoutSeconds: 2,
  },
};

const mockLogger = mockServices.logger.mock();

const { server } = await startTestBackend({
  features: [
    serviceHealthPlugin,
    prometheusHealthModule,
    mockServices.rootConfig.factory({ data: fakeConfig }),
    mockLogger.factory,
  ],
});
```

You can assert that the logger was called, configuration was read accurately, and service dependencies were used as intended. For tests needing only default behavior, use default mock factories to minimize setup.

### 6.4. Testing HTTP calls to external systems

If a provider calls Prometheus, GitHub, or another HTTP service, use MSW to intercept real requests and return stubbed responses. Backstage provides registerMswTestHooks to manage MSW lifecycle setup and teardown while rejecting unhandled requests.

Verify:

- URLs, HTTP methods, and query parameters are accurate.
- Authorization headers match the contract.
- Valid responses map properly to domain models.
- 401/403/429/5xx responses are handled cleanly.
- Timeouts, malformed JSON, and network errors do not hang tests.
- Tests never accidentally send traffic to production environments.

Do not merely mock HTTP client methods if your goal is to verify outgoing requests. Intercepting at the network layer tests URLs, headers, serialization, and error mapping together.

### 6.5. Testing databases and migrations

If a module includes custom migrations or queries, use TestDatabases from @backstage/backend-test-utils to run against all database engines the package commits to supporting. Create one TestDatabases instance per test file since spinning up database containers carries startup overhead.

Verify:

- Migrations run cleanly on an empty database.
- Migrations are repeatable per the migration framework.
- Indexes, foreign keys, and unique constraints are correct.
- Queries do not rely on implicit row ordering.
- Table names do not collide with the target plugin or other modules.
- Schema upgrades preserve existing data.
- Rollbacks or forward-fixes have a clear procedure.

Fast local tests may use SQLite if supported by the test harness; CI should run against the actual production-supported database engines. Never infer PostgreSQL compatibility solely from SQLite test passes.

### 6.6. Testing service factories

If an extension requires a custom backend service factory, use ServiceFactoryTester to instantiate the service with mocked dependencies. Verify the factory receives the expected config, logger, database, or other services and returns a working implementation.

## 7. Managing Compatibility Between Plugins and Modules

### 7.1. Extension points are public APIs

External modules depend on extension points as API contracts. When a plugin alters an interface, ID, or method semantics, published modules may fail to compile or stop working.

Best practices:

- Export extension points from the plugin's node library package.
- Keep interfaces small and strongly typed.
- Use stable IDs namespaced by plugin and purpose.
- Avoid exposing internal classes, database schemas, or implementation details.
- Add only necessary methods.
- Validate duplicate IDs and invalid inputs upon registration.
- Write integration tests using real modules or fixture modules.

Multiple small extension points with few methods evolve more smoothly than one large extension point mixing unrelated features.

### 7.2. Adding fields and changing interfaces

When new requirements emerge, favor backward-compatible changes:

- Add optional methods or capabilities with default behaviors.
- Add optional fields to input objects.
- Preserve existing method names and data semantics.
- Never switch a return type from synchronous to asynchronous without a migration path.
- Never turn an optional field into a required one in a minor release.
- Never alter callback execution order or semantics that modules rely on.

When an incompatible interface change is required, never abruptly modify an active extension point. Deprecate the old extension point and create a new one—for example, healthProvidersV2ExtensionPoint—and support both in the plugin during a transition period.

### 7.3. Package boundaries and dependencies

A module should depend on the node package containing the extension point rather than directly on the backend plugin package. This avoids pulling in extra plugin instances or creating duplicate installations.

Check package.json for:

- peerDependencies: Backstage/plugin library versions the module expects.
- dependencies: actual runtime dependencies of the module.
- exports: public entry points consumers are allowed to import.
- files: schema files and artifacts required when publishing.
- Compatibility between the plugin node package version and the module package version.

Never deep-import internal files like plugin-backend/dist/.... Import only symbols exported publicly by the package.

### 7.4. Versioning rules

| Change | Version handling |
| --- | --- |
| Bug fix without changing contract | Patch |
| Adding an extension point or compatible capability | Minor |
| Deprecating an API while still supporting the old one | Minor, with migration notes |
| Removing an old API or breaking contract compatibility | Major |
| Upgrading Backstage peer dependencies | Evaluate release and compatibility matrix separately |

Follow your monorepo's versioning policy and release process. For @internal packages, versions may be synchronized across the workspace; for publicly published packages, enforce semver and explicit peer dependencies.

### 7.5. Deprecation and migration

A sound process for changing an extension point includes:

1. Publish the new extension point and migration docs.
2. Retain the old extension point during a transition window.
3. Have the plugin accept extensions from both contracts if feasible.
4. Update internal modules and integration examples.
5. Check known community modules or consumers.
6. Document deprecation warnings in release notes.
7. Remove the old extension point only in a major release on a communicated schedule.

Even if a change only affects internal organizational modules, notify owners, update peer dependencies, and run integration tests before bumping versions.

### 7.6. Lifecycle compatibility and startup failures

Modules initialize before the target plugin; if a module registers a provider that fails to connect to an external system, decide whether that failure is fatal or merely disables the module. Factory-based extension points can receive ExtensionPointFactoryContext and call reportModuleStartupFailure to attribute startup failures to the contributing module rather than failing the target plugin entirely.

Use this mechanism when the extension is safely isolatable and the plugin can still operate without the failing module. If the plugin cannot ensure correctness without a required extension, fail startup explicitly. Never swallow errors and let APIs return incomplete or misleading data without operational signals.

### 7.7. Module routes and database tables are also contracts

If a module adds HTTP handlers, prefix routes with /modules/<module-id>/... to avoid colliding with the plugin or other modules. If a module creates database tables, prefix table names with the package/module ID to avoid schema collisions. When changing paths or table names, provide corresponding migrations and notify consumers if those APIs are used externally.

## 8. Operations and Diagnostics

### 8.1. Logging and observability

Every module should log enough context to identify the module and its active operation. Track:

- Plugin ID and module ID.
- Count of registered extensions.
- Initialization duration and provider connection duration.
- Configuration, authentication, or upstream errors.
- Scheduled task status if the module uses the scheduler.
- Database migration versions and results.
- API error rates if the module registers its own routes.

Never log tokens, passwords, private keys, or full config objects. Use structured logging and correlation/request IDs when available.

### 8.2. Common symptoms and resolutions

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Module has no effect | Not added to the backend instance | Check backend.add(import(...)) and package entry point |
| Plugin does not see provider/action | Extension point unregistered or module init incomplete | Check registerExtensionPoint, deps, and module init |
| Module cannot find extension point | Imported wrong node package or wrong public export | Check package dependencies and exports |
| Backend startup reports duplicate ID | Two modules register the same provider/action ID | Use unique IDs or handle collisions explicitly |
| Plugin inits before module finishes registering | Module init did not resolve properly or lifecycle misunderstood | Complete registration inside module init; never register post-startup |
| Config key rejected | Missing schema or wrong data type | Check configSchema and run config:check |
| Production config missing fields | Config file omitted from CLI or secret not injected | Verify all --config flags and environment variables |
| Module cannot reach external service | Wrong endpoint, credential, TLS, or network issue | Check config and mock/real connectivity |
| HTTP handler returns 404 | Wrong plugin prefix or module route unmounted | Check paths and router service |
| HTTP handler collision | Multiple modules register identical routes | Use distinct prefixes per module ID |
| Migration fails on deploy | Table name collision or incompatible migration | Check namespaces, migration order, and DB engine |
| Module build fails after upgrade | Extension point type changed or peer dependency skew | Check release notes, node package version, and contract |
| Plugin crashes due to one module error | Startup errors unclassified | Use module startup failure reporting or fail explicitly based on criticality |
| Tests pass on SQLite but fail in production | Engine-specific SQL or migration behavior | Run TestDatabases on actual supported engines |

### 8.3. Pre-release checklist

- Plugin and module are installed in the same backend instance.
- pluginId and moduleId are accurate and unique.
- Extension point is exported from the public node package.
- Module does not directly import the target plugin's backend implementation.
- All extensions are registered before module init resolves.
- Config schema is published alongside the package.
- Secrets do not leak to the frontend or logs.
- config:check passes against all deployment config files.
- Unit and integration tests verify extension registration.
- External HTTP requests are mocked with MSW.
- Database migrations are tested on supported engines.
- Peer dependencies and version compatibility are verified.
- Deprecation and migration notes are up to date.
- Logs, metrics, and startup failures are diagnosable.

## 9. Hands-on Practice: Extending Service Health with a Prometheus Provider

### Context

The Developer Portal needs to aggregate service health from Prometheus. The service-health plugin owns the API and UI; a separate backend module integrates with Prometheus to fetch data. The Platform team wants to toggle the module per environment, test it independently, and upgrade the plugin without breaking the extension contract.

### Implementation steps

1. Create a node library package containing HealthProvider and healthProvidersExtensionPoint.
2. Export the extension point from the node package's public entry point.
3. In the backend plugin, call registerExtensionPoint and store providers by ID.
4. In plugin init, read the registered providers and expose an API to list or query them.
5. Create the prometheus-provider module with createBackendModule.
6. Set pluginId to service-health and moduleId to prometheus-provider.
7. Inject the extension point and logger via deps.
8. Register the Prometheus provider inside module init.
9. Declare a config schema for endpoint, timeout, and secret token.
10. Read config using coreServices.rootConfig; never log the token.
11. Add the module to the same backend instance as the service-health plugin.
12. Write unit tests for the provider using a mocked HTTP client.
13. Write integration tests using startTestBackend and Supertest to confirm the provider appears.
14. Use MSW to test Prometheus requests and error responses.
15. If the module includes migrations, run database tests on production-supported engines.
16. Run backstage-cli config:check against local and production configs.
17. Attempt to register two providers with the same ID to verify collision detection.
18. Test the module without credentials to verify startup failure or disabled behavior as designed.
19. Add an optional field to the extension contract and verify older modules continue working.
20. Document versions, peer dependencies, and migration guidance before release.

### Completion criteria

- Extension point has a small interface, stable ID, and public export.
- Plugin registers the implementation before init.
- Module depends only on the target plugin's node package.
- Module initializes before the plugin and registers the provider during init.
- Config schema validates endpoint, timeout, and secret.
- Secrets exist only on the backend and never appear in logs.
- Integration tests confirm the plugin receives the module.
- External HTTP tests send no real outbound traffic.
- Database migrations are verified on supported engines.
- Collisions, config errors, and startup failures yield deterministic outcomes.
- A versioning/deprecation plan exists for the extension point.
- Release checklist and operational runbook are documented.

### Self-check questions

1. How does a backend module differ from a backend plugin?
2. Why must a module be installed in the same backend instance as its target plugin?
3. Which API creates an extension point?
4. Why should extension points be exported from a node library package?
5. Can a single module extend multiple plugins?
6. Why must all modules finish init before the target plugin initializes?
7. When should static configuration be used instead of an extension point?
8. What role does configSchema in package.json play?
9. How do @visibility secret and @deepVisibility secret differ?
10. Which behaviors does startTestBackend help verify?
11. Why is MSW needed when testing external HTTP calls?
12. Why isn't passing SQLite tests enough to guarantee PostgreSQL migrations work?
13. How should two modules registering the same ID be handled?
14. When an extension point has a breaking change, how should the new contract be introduced?
15. When should a module startup failure be reported instead of halting the target plugin's startup?

## 10. Principles for Configuration, Testing, and Compatibility Management

- Use static configuration for values varying by environment; use extension points for code-level behavioral extensions.
- Design extension points with small interfaces, stable IDs, and clear public exports.
- Install modules in the same backend instance as the target plugin and extend only one plugin per module.
- Complete extension registration during module init.
- Declare service dependencies explicitly via deps.
- Define config schemas in packages and validate them with the Backstage CLI.
- Keep secrets on the backend using secret managers/environment variables and never log credentials.
- Test plugins together with modules in startTestBackend, not just isolated classes.
- Use mock services, Supertest, MSW, and TestDatabases based on dependency type.
- Test ID collisions, startup failures, migrations, and API contracts.
- Manage peer dependencies, semver, and public exports.
- Deprecate old extension points before migrating to breaking new contracts.
- Maintain separate route and database namespaces for modules.
- Document release notes, migration guides, and operational checklists on every upgrade.

## References

- [Backstage — Backend System](https://backstage.io/docs/backend-system/): plugin, module, and service architecture and how backends are assembled.
- [Backstage — Backend Plugin Extension Points](https://backstage.io/docs/backend-system/architecture/extension-points/): designing, registering, and managing extension points.
- [Backstage — Plugin Modules](https://backstage.io/docs/backend-system/architecture/modules/): module lifecycle, dependencies, and initialization order.
- [Backstage — Building Backend Plugins and Modules](https://backstage.io/docs/next/backend-system/building-plugins-and-modules/index/): building plugins/modules, HTTP handlers, and database access.
- [Backstage — Testing Backend Plugins and Modules](https://backstage.io/docs/next/backend-system/building-plugins-and-modules/testing/): backend test harness, mock services, MSW, database tests, and service factory tests.
- [Backstage — Defining Configuration for your Plugin](https://backstage.io/docs/conf/defining/): config schemas, visibility, and validation.
- [Backstage — Static Configuration](https://backstage.io/docs/conf/): configuring and validating Backstage configuration.
- [Backstage — New Backend System](https://backstage.io/docs/plugins/new-backend-system/): backend features, services, modules, and extension points.
- [Backstage — mockServices API](https://backstage.io/api/stable/variables/_backstage_backend-test-utils.index.mockServices.html): mocking core services in unit/integration tests.
- [Backstage — Setting up CI](https://backstage.io/docs/getting-started/ci/): validating config and builds in CI.
