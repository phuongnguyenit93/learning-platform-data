# Designing an Extension Point with a Stable Interface

## Learning Objectives

After this lesson in the **Backend Extensions** chapter, you will be able to:

1. Explain how an extension point addresses the need to extend a backend plugin.
2. Distinguish static configuration, extension points, and services in the Backstage backend system.
3. Design a small public interface with clear responsibilities and minimal implementation coupling.
4. Place the extension point in a node library package so modules integrate without directly depending on the backend plugin.
5. Register the extension point in a plugin and implement a backend module that consumes it.
6. Choose between an append-only model for multiple extensions and a singleton model replacing default behavior.
7. Manage initialization order, startup failures, and public API compatibility.
8. Test the contract and plan extension point upgrades without unexpected breaking changes.

In the **DEVOPS_BACKSTAGE** module, backend plugins provide foundational capabilities for Software Catalog, TechDocs, Scaffolder, CI/CD integrations, and DevOps tooling. Organizations often need to customize how a plugin performs part of its workflow—for example, adding a release source, selecting a Kubernetes cluster supplier, adding a Catalog processor, or registering a Scaffolder action. An extension point lets a plugin publish a controlled contract so backend modules can plug in additional behavior. The quality of that contract determines the plugin's extensibility and stability across releases.

## 1. What Is an Extension Point?

An extension point is an interface published by a backend plugin so backend modules can register extending behavior. The plugin decides which points are customizable and which methods may be invoked. Modules provide implementations matching that contract.

Examples:

- The Catalog backend exposes extension points for modules to register Entity Providers or Processors.
- The Scaffolder backend exposes an extension point for modules to register custom actions.
- The Kubernetes backend can expose an extension point for modules to supply a Cluster Supplier.
- An internal Release backend can expose an extension point for modules to add providers reading releases from GitHub, GitLab, or a custom CI/CD system.

An extension point has a reference object similar to a service reference, with an important difference: the plugin owns and registers the extension point's implementation; an extension point has no separate service factory. Only modules extending the right plugin can use that plugin's extension point.

```mermaid
flowchart TB
  subgraph PKG["Release plugin packages"]
    NODE["release-node<br/>Public contract + extension point"]
    PLUGIN["release-backend<br/>Registers extension point"]
  end
  subgraph MODS["Backend modules"]
    M1["GitHub release module"]
    M2["GitLab release module"]
  end
  EP["ReleaseProvidersExtensionPoint"]
  SERVICE["Release service"]
  API["Release HTTP API"]
  NODE --> PLUGIN
  NODE --> M1
  NODE --> M2
  PLUGIN --> EP
  M1 -->|"addProvider"| EP
  M2 -->|"addProvider"| EP
  EP --> SERVICE
  SERVICE --> API
```

An extension point is not an API for two plugins to call one another directly. It is an extension contract between a target plugin and modules installed in the same backend instance. If two independent plugins need to exchange data, use an API/service contract aligned with the backend architecture rather than forcing an extension point into an inter-plugin communication channel.

## 2. When to Use Configuration, Services, or Extension Points

Not every customization calls for an extension point. Choose the simplest mechanism that satisfies the requirement.

| Mechanism | Use when | Example |
| --- | --- | --- |
| Static configuration | Operators select values or behaviors among known built-in options | Choosing github vs. gitlab provider, setting endpoints, timeouts |
| Service | Multiple plugins share a runtime capability with an injected implementation | Logger, database, discovery, catalog client |
| Extension point | Plugin must allow modules to contribute implementations in code | Adding multiple Scaffolder actions, Catalog processors, release providers |
| Backend module | Packaging an extension that can be installed/removed independently | Module adding a GitHub release provider to the Release plugin |

Backstage documentation recommends preferring static configuration whenever possible. Configuration fits when the plugin only needs to pick among implementations already built into the plugin. Extension points fit when integrators need to supply custom code implementations that the plugin cannot know ahead of time.

For instance, if the Release plugin only needs to choose between two built-in providers, it can be configured via:

```yaml
release:
  provider: github
  github:
    organization: acme
    timeout: 10s
```

If an organization wants to write its own provider for an internal release system, an extension point is more suitable because the plugin needs to receive an implementation object from a module.

## 3. Principles for Designing a Stable Contract

An extension point is a public API. Once external modules depend on the interface, changing a method or type can break many packages at once. Design contracts using the following principles.

### One interface, one clear responsibility

Name it after the capability the plugin opens for extension, not after an internal implementation class. For example, **ReleaseProvidersExtensionPoint** clearly conveys intent; **ReleaseBackendInternals** fails to clarify what modules are allowed to do.

Expose multiple small extension points when customization groups have distinct lifecycles, rather than one large interface mixing unrelated methods. For example, you might split:

- `release.providers`: registering release sources.
- `release.enrichers`: enriching release metadata.
- `release.retention`: customizing history retention policies.

Do not create an extension point merely to wrap an internal method without an actual extensibility need. Every public contract incurs long-term compatibility obligations.

### Expose only the necessary data types

Contracts should use stable interfaces and DTOs. Avoid exporting a Knex client, database table model, Express router, internal class, or the plugin's dependency container. Those details couple modules to implementation choices and make the plugin hard to evolve.

Example of a suitable contract:

```ts
export interface ReleaseSummary {
  version: string;
  environment: string;
  deployedAt: string;
  status: 'succeeded' | 'failed' | 'running';
}

export interface ReleaseProvider {
  readonly id: string;
  initialize?(): Promise<void>;
  getLatestRelease(
    entityRef: string,
  ): Promise<ReleaseSummary | undefined>;
}
```

`ReleaseSummary` is a DTO the plugin can maintain across many implementations. `ReleaseProvider` describes the exact behavior a module must supply. The module does not need to know whether the plugin uses REST, GraphQL, a database, or a specific SDK.

In this example, `initialize` is an optional hook for the provider to open connections or validate config at backend startup. The plugin must invoke this hook if the provider requires initialization and only serve requests after it completes; `getLatestRelease` is called during queries. If providers hold resources, the contract must also specify how the plugin closes them on shutdown.

### Use options objects when the contract may grow

If a method needs multiple parameters, prefer an options object over a list of positional arguments:

This is an alternative variant replacing the method signature in the previous example; do not declare two interfaces with the same name in the same package.

```ts
export interface ReleaseQueryOptions {
  entityRef: string;
  environment?: string;
  includePrerelease?: boolean;
}

export interface ReleaseProvider {
  readonly id: string;
  initialize?(): Promise<void>;
  getLatestRelease(
    options: ReleaseQueryOptions,
  ): Promise<ReleaseSummary | undefined>;
}
```

Options objects make it easier to add optional properties later. Even so, never add a new field and silently alter the meaning of an existing one. Document defaults, nullability, time units, precedence rules, and handling of invalid values.

### Define error behavior explicitly

The contract should specify:

- Whether a method returns `undefined` when data is missing or throws an error.
- How authentication errors, network errors, and data errors are distinguished.
- Whether providers can be invoked concurrently.
- Whether the plugin enforces timeouts or retries, or delegates them to the provider.
- Whether results are cached and what data forms the cache key.
- Whether concurrent requests can call the provider simultaneously and what level of reentrancy/concurrency safety the implementation must guarantee.

Never force modules to depend on internal error message strings or private class names. Use public error types/codes if callers must branch on error categories.

### Establish clear boundaries and ownership

The contract should state who is responsible for:

- Validating IDs and rejecting duplicate registrations.
- Closing provider connections or releasing resources.
- Timeouts, retries, and cancellation.
- Logging and metrics.
- Data access permissions.
- Precedence ordering if multiple implementations exist.

If the plugin manages the provider lifecycle, the module only registers the implementation; the plugin is responsible for invoking and closing the provider per the published contract. Never leave both sides assuming the other will close resources.

## 4. Placing the Extension Point in a Node Library Package

A plugin's extension point should be exported from a node library package, such as `@backstage/plugin-catalog-node`. This allows modules to depend on the contract without depending directly on the backend plugin package. This structure reduces the chance of pulling in duplicate plugin packages and lets the public API evolve separately from the implementation.

Example layout:

```text
plugins/
├── release-backend/
│   └── src/
│       └── plugin.ts
├── release-node/
│   └── src/
│       ├── index.ts
│       ├── types.ts
│       └── extensionPoints.ts
└── release-backend-module-github/
    └── src/
        └── module.ts
```

`release-node` holds the public contract. Both the backend plugin and modules import this node package. Modules never need to import `release-backend` to access types or extension points.

### Defining the extension point

File `release-node/src/extensionPoints.ts`:

```ts
import { createExtensionPoint } from '@backstage/backend-plugin-api';
import type { ReleaseProvider } from './types';

export interface ReleaseProvidersExtensionPoint {
  addProvider(provider: ReleaseProvider): void;
}

export const releaseProvidersExtensionPoint =
  createExtensionPoint<ReleaseProvidersExtensionPoint>({
    id: 'release.providers',
  });
```

File `release-node/src/types.ts`:

```ts
export interface ReleaseSummary {
  version: string;
  environment: string;
  deployedAt: string;
  status: 'succeeded' | 'failed' | 'running';
}

export interface ReleaseProvider {
  readonly id: string;
  initialize?(): Promise<void>;
  getLatestRelease(
    entityRef: string,
  ): Promise<ReleaseSummary | undefined>;
}
```

Export the public API via the entry point:

```ts
export {
  releaseProvidersExtensionPoint,
  type ReleaseProvidersExtensionPoint,
} from './extensionPoints';

export type {
  ReleaseProvider,
  ReleaseSummary,
} from './types';
```

The extension point ID must be stable, unique within the plugin scope, and reflect the capability—for example, `release.providers`. Avoid naming the ID after the first module since multiple different modules may share the contract.

## 5. Registering the Extension Point in the Backend Plugin

The plugin must register the extension point implementation inside the `register` callback using `env.registerExtensionPoint`. Plugins typically store module-contributed implementations in a collection and consume that collection during `init`.

Example:

```ts
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';
import {
  releaseProvidersExtensionPoint,
  type ReleaseProvider,
} from '@internal/plugin-release-node';
import { ReleaseService } from './services/ReleaseService';

export const releasePlugin = createBackendPlugin({
  pluginId: 'release',
  register(env) {
    const providers = new Map<string, ReleaseProvider>();

    env.registerExtensionPoint(
      releaseProvidersExtensionPoint,
      {
        addProvider(provider) {
          if (providers.has(provider.id)) {
            throw new Error(
              'Release provider ID already registered: ' + provider.id,
            );
          }
          providers.set(provider.id, provider);
        },
      },
    );

    env.registerInit({
      deps: {
        logger: coreServices.logger,
      },
      async init({ logger }) {
        const releaseService = new ReleaseService(
          [...providers.values()],
          logger,
        );

        // Register releaseService with the plugin's router or internal services.
      },
    });
  },
});

export default releasePlugin;
```

Key points:

1. The extension point is registered in `register`, before plugin initialization.
2. `addProvider` validates duplicate IDs immediately when a module registers.
3. The plugin reads the provider list in `init`, after modules finish registering.
4. The plugin interacts solely with the `ReleaseProvider` interface, unaware of specific module classes.
5. `ReleaseService` is an internal implementation; do not export this class as part of the extension contract unless modules need to use it.

In this example, the plugin manages the Map and takes responsibility for using providers. If providers require asynchronous initialization, the contract must define that step and the plugin must wait for completion before serving requests.

## 6. Writing a Backend Module Using the Extension Point

A module declares the target plugin via `pluginId`, defines its own `moduleId`, and declares the extension point in `registerInit` dependencies.

Example module supplying releases from GitHub:

```ts
import {
  coreServices,
  createBackendModule,
} from '@backstage/backend-plugin-api';
import {
  releaseProvidersExtensionPoint,
} from '@internal/plugin-release-node';
import { GitHubReleaseProvider } from './GitHubReleaseProvider';

export default createBackendModule({
  pluginId: 'release',
  moduleId: 'github-release-provider',
  register(env) {
    env.registerInit({
      deps: {
        release: releaseProvidersExtensionPoint,
        config: coreServices.rootConfig,
        logger: coreServices.logger,
      },
      async init({ release, config, logger }) {
        const provider = new GitHubReleaseProvider({
          config,
          logger,
        });

        release.addProvider(provider);
      },
    });
  },
});
```

This module:

- Extends only the `release` plugin.
- Imports the extension point and types from the node library package.
- Creates the `GitHubReleaseProvider` implementation.
- Registers the provider via `release.addProvider`.
- Never accesses the Release plugin's internal Map or classes.

In the backend app, install the plugin and module side by side:

```ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@internal/plugin-release-backend'));
backend.add(import('@internal/plugin-release-backend-module-github'));

backend.start();
```

The module must be installed in the same backend instance as the target plugin. A module extends only one plugin; a module may use multiple extension points published by that plugin. A module is not a mechanism for a single package to arbitrarily extend multiple distinct backend plugins.

## 7. Initialization Order and Lifecycle Limits

The backend system initializes all modules of a plugin before calling `init` on that plugin. Promises returned by modules in `init` must resolve before the plugin begins `init`. Therefore, the plugin can read collections populated by modules as soon as its `init` starts.

Overall sequence:

```mermaid
sequenceDiagram
  participant Backend
  participant Plugin as Release plugin
  participant Module as GitHub module
  Backend->>Plugin: register()
  Plugin->>Plugin: registerExtensionPoint()
  Backend->>Module: register()
  Backend->>Module: init()
  Module->>Plugin: release.addProvider(provider)
  Module-->>Backend: init promise resolved
  Backend->>Plugin: init()
  Plugin->>Plugin: Read providers and build service
  Plugin-->>Backend: init promise resolved
```

Once a module's `init` completes, the module cannot continue calling the extension point to alter startup configuration. This is why `addProvider` is meant for registering implementations during the startup phase, not for dynamically updating providers per HTTP request.

If implementations need to change while the backend is running, design a dedicated runtime service/API with clear semantics, concurrency control, and lifecycle management. Do not treat an extension point as an arbitrary registry open to unbounded post-startup mutation.

### Distinguishing registration from runtime invocation

An extension point typically accepts implementations during initialization. The plugin then invokes provider methods on incoming requests:

- Startup: module registers the provider.
- Plugin init: plugin validates the provider list and constructs the service.
- Runtime: service calls `getLatestRelease(entityRef)`.
- Shutdown: plugin releases resources if the contract requires provider cleanup.

Separating these two phases makes the contract easier to test and prevents modules from mutating plugin structure while requests are in flight.

## 8. Choosing Append-Only Multi-Module vs. Single-Override Models

Backstage extension points generally fit two patterns.

### Append-only model: multiple modules can contribute

For example, Scaffolder allows multiple modules to register actions. The extension point provides `addAction(action)`. The plugin stores actions in a Map and rejects duplicate IDs.

Benefits:

- Multiple independent modules can be installed.
- Removing a module removes its implementations on the next startup.
- No `removeAction` API is needed just to clean up the registry at runtime.
- The plugin can validate uniqueness at startup.

This pattern fits providers, processors, actions, validators, or handlers that can coexist.

### Singleton model: one module replaces default behavior

If a plugin should only have one task runner, scheduler, or policy implementation, use a setter such as `setTaskRunner`. The plugin rejects registration if multiple modules attempt to configure it:

```ts
export interface TaskRunnerExtensionPoint {
  setTaskRunner(taskRunner: TaskRunner): void;
}

let taskRunner: TaskRunner | undefined;

const implementation: TaskRunnerExtensionPoint = {
  setTaskRunner(next) {
    if (taskRunner) {
      throw new Error('Task runner may only be configured once');
    }
    taskRunner = next;
  },
};
```

This is clearer than silently picking the last implementation or depending on module registration order. If no module is installed, the plugin can fall back to a default implementation.

### Choosing a model by business requirement

| Question | Suitable model |
| --- | --- |
| Can multiple providers be installed simultaneously? | Append-only |
| Does each module contribute a handler with a distinct ID? | Append-only |
| Should only one implementation override the default? | Singleton setter |
| Are priority or fallback rules needed across multiple providers? | Append-only, with explicit priority rules |
| Is runtime removal/replacement needed? | Dedicated runtime management API, not just a startup extension point |

## 9. Factory-Based Extension Points and Startup Failures

In simple registration, the plugin provides one shared implementation of the extension point. In some scenarios, a plugin wants to attribute startup errors to the specific module supplying an implementation rather than failing the target plugin without attribution.

Backstage supports factory-based registration. The factory receives `ExtensionPointFactoryContext` and creates a per-module implementation. The context provides `reportModuleStartupFailure` so the plugin can report failures scoped to a specific module.

Condensed example:

```ts
import type { ExtensionPointFactoryContext } from '@backstage/backend-plugin-api';

type ProviderEntry = {
  provider: ReleaseProvider;
  context: ExtensionPointFactoryContext;
};

const providers: ProviderEntry[] = [];

env.registerExtensionPoint({
  extensionPoint: releaseProvidersExtensionPoint,
  factory: context => ({
    addProvider(provider) {
      providers.push({ provider, context });
    },
  }),
});
```

When the plugin initializes providers:

```ts
for (const { provider, context } of providers) {
  try {
    await provider.initialize?.();
  } catch (error) {
    context.reportModuleStartupFailure({
      error: new Error('Failed to connect release provider: ' + provider.id),
    });
  }
}
```

In real implementations, preserve the root cause when wrapping errors, such as using `ForwardedError` from `@backstage/errors`. Factory-based registration is valuable when individual modules must be identifiable in startup logs/status. If attributing error origin is unnecessary, direct registration is simpler.

Do not force every extension point to use a factory. Use it only when error attribution and isolated startup failure handling deliver concrete operational value.

## 10. Versioning and Evolving the Contract

An extension point is a public API and requires a versioning strategy. Once external modules implement an interface, breaking changes can break builds or runtimes across those modules.

### Changes that are typically safe additions

Depending on how the contract is defined and used by callers, the following changes are generally lower risk:

- Adding a new, independent extension point.
- Adding an optional field to an options object with sensible defaults.
- Adding a new response DTO field that older callers do not need to consume.
- Adding a new optional method to an interface not required on older implementations.

Even so, additive changes must still be checked against TypeScript structural typing, runtime validation, and how callers destructure objects. Never assume every "additive" change is automatically compatible.

### Changes that risk breaking compatibility

- Renaming or deleting a method.
- Changing required parameters or return types.
- Changing method semantics without changing its name.
- Changing an extension point ID already used by modules.
- Adding a required method to an interface that external modules must implement.
- Changing provider ordering or selection rules.
- Changing lifecycle, invocation timing, or cleanup responsibilities.

### Strategy when a breaking change is necessary

Backstage recommends deprecating the old extension point and creating a new one with a distinct name/ID. You can use a version suffix like `releaseProvidersV2ExtensionPoint`.

Recommended process:

1. Keep the V1 extension point and mark it deprecated in the public API.
2. Create V2 with the new contract without altering V1 semantics.
3. Have the plugin support both V1 and V2 during a transition period if feasible.
4. Update internal modules and guide external modules toward V2.
5. Publish a migration guide, changelog, and target removal timeline for V1.
6. Remove V1 only in a breaking-change release per your versioning policy.

Never silently alter the V1 interface and expect modules to update themselves.

## 11. Public API Packages and Contract Documentation

To allow independent modules to consume an extension point safely, manage public exports like an API package.

Recommendations:

- Export extension points and public types from the node library package.
- Use public/alpha release stages appropriate to API maturity.
- Do not export internal implementation classes, internal registries, or database models unless modules need them.
- Use Backstage API reports to track public API changes if the package is configured for them.
- Clearly document the extension point's purpose, lifecycle, duplicate handling, error behavior, and module examples.
- Keep the node package's dependencies lightweight; do not pull the entire backend plugin into modules.
- Align node library package versions with plugin packages per workspace release policies.

A module should depend on the target plugin's node library package, such as `@backstage/plugin-catalog-node`, rather than importing extension points from `@backstage/plugin-catalog-backend`. This keeps modules decoupled from the implementation package and lowers the risk of duplicate plugin installations.

## 12. Testing Extension Points and Modules

Contracts should be tested at three layers:

| Test layer | Goal |
| --- | --- |
| Type/API test | Module can import the public contract and implement the interface |
| Plugin unit test | Plugin registers the extension point, validates duplicates, and uses implementations properly |
| Integration test | Backend installs plugin and module together, initializes in the right order, and requests use registered providers |

Scenarios to test:

- No modules installed: plugin uses defaults or reports an "unconfigured" state by design.
- One module installed: provider is called and returns expected results.
- Multiple modules installed: all providers register, or singleton guard rejects the second module.
- Two modules register duplicate IDs: startup fails with a clear message.
- Module init fails: failure is attributed to the right module, especially with factory-based extension points.
- Provider returns `undefined`, times out, or hits upstream error: plugin handles it per contract.
- Module and plugin packages have version skew: build/tests catch incompatibilities.
- Plugin shutdown: provider resources are properly released if required by the contract.

Backstage provides backend test utilities in `@backstage/backend-test-utils` to spin up test backends, mock services, and test HTTP endpoints. Use them to install plugins and modules together in a test backend instance rather than only calling provider methods directly.

## 13. Troubleshooting

| Symptom | Possible cause | How to verify |
| --- | --- | --- |
| Module reports extension point not found | Wrong pluginId, wrong node package import, or target plugin not installed | Check pluginId, package exports, and backend registration |
| Module is never called | Module not added to backend or not in the same backend instance | Check backend.add and deployment topology |
| Extension point has no implementation | Plugin forgot to call env.registerExtensionPoint | Inspect the plugin's register callback |
| Plugin init does not see provider | Module did not finish registering or init did not await async work | Inspect module init promise and startup sequence |
| Duplicate provider ID | Two modules register the same ID | Change ID or clarify ownership |
| Module directly imports backend plugin | Wrong package dependency layer | Move the contract to the node library package |
| TypeScript reports interface mismatch | Public contract changed or package version mismatch | Check API reports, changelog, and versions |
| Plugin startup fails due to one bad module | Module error attributed to plugin or factory context unused | Consider factory-based extension point and module startup failure reporting |
| Module keeps calling extension point post-startup | Confusing registration API with runtime API | Move dynamic updates to a dedicated service/API |
| Adding a new method breaks older module builds | Adding a required interface method is breaking | Make the method optional or introduce a V2 contract |

## 14. Extension Point Design Checklist

- [ ] Confirmed the requirement cannot be solved simply via static configuration.
- [ ] Extension point extends a single clear responsibility.
- [ ] Interfaces and DTOs do not leak internal implementations.
- [ ] Extension point is exported from a node library package.
- [ ] ID is namespaced by plugin and stable.
- [ ] Append-only vs. singleton setter semantics clearly defined.
- [ ] Duplicate IDs and registration conflicts are handled.
- [ ] Contract documents lifecycle, errors, timeouts, concurrency, and cleanup.
- [ ] Plugin registers the extension point inside register.
- [ ] Module uses matching pluginId, unique moduleId, and the same backend instance.
- [ ] Module imports the node library, never the backend plugin package directly.
- [ ] Plugin reads the registry only after module init completes.
- [ ] Factory-based failure reporting is used if errors must be attributed per module.
- [ ] API report/changelog and deprecation/V2 strategy are in place.
- [ ] Unit, type, and integration tests cover registration scenarios.

## 15. Hands-on Practice

**Context:** The Platform team develops release-backend. The portal must support multiple release systems: GitHub Releases, GitLab Releases, and an internal release system. The team wants per-provider modules to be installable without editing the Release plugin's code.

**Requirements:**

1. Create the release-node package containing ReleaseSummary, ReleaseProvider, and releaseProvidersExtensionPoint.
2. Design the provider interface with a unique ID and a method fetching releases by entity reference.
3. Build the extension point using the append-only pattern.
4. In the Release plugin, register the extension point and store providers in a Map.
5. Validate duplicate provider IDs and construct ReleaseService from the provider list after module initialization.
6. Create GitHub and GitLab modules, each importing the contract from release-node.
7. Install the plugin and both modules in the same backend instance.
8. Test zero providers, one provider, multiple providers, and duplicate IDs.
9. Simulate a provider failing during initialization; consider a factory-based extension point to attribute the error to the specific module.
10. Document the public API, lifecycle rules, error handling, and V2 strategy when breaking changes become necessary.

**Completion criteria:** modules depend only on the node library; the plugin owns the registry; providers register before plugin init; duplicate IDs are rejected; runtime uses the public interface; provider failures are clearly attributed; tests confirm initialization order and compatibility.

## 16. Self-Check Questions

1. How does an extension point differ from a service reference?
2. Why should a plugin's extension point be exported from a node library package?
3. When should static configuration be used instead of an extension point?
4. Why is having multiple small extension points better than one large interface?
5. At what stage is env.registerExtensionPoint called?
6. Why can a plugin read registered extensions inside init?
7. Where must a backend module be installed relative to its target plugin?
8. When should you use append-only versus a singleton setter?
9. What operational problem do factory-based extension points solve?
10. When a breaking change is needed, why create a V2 extension point instead of editing the old interface?

**Hints:** an extension point is a plugin-provided contract without a service factory like a service reference; a node package prevents modules from directly depending on the plugin implementation; configuration fits static selections; small interfaces are easier to maintain; registration happens in the register callback; module init completes before plugin init; modules share the same backend instance and extend only one plugin; append-only supports multiple implementations, singleton enforces one; factory context attributes failures to the module; V2 preserves compatibility for existing modules.

## References

- [Backstage – Backend Plugin Extension Points](https://backstage.io/docs/backend-system/architecture/extension-points/) — definition, registration, factory-based extension points, and contract design principles.
- [Backstage – Plugin Modules](https://backstage.io/docs/backend-system/architecture/modules/) — module initialization order, extension point dependencies, and package boundaries.
- [Backstage – Backend System](https://backstage.io/docs/backend-system/) — plugins, modules, services, and backend instances.
- [Backstage – Building Backend Plugins and Modules](https://backstage.io/docs/backend-system/building-plugins-and-modules/) — creating plugins/modules and using extension points.
- [Backstage – Migrating your Backend Plugin](https://backstage.io/docs/backend-system/building-plugins-and-modules/migrating/) — examples of extending plugins with extension points and modules.
- [Backstage – Release & Versioning Policy](https://backstage.io/docs/overview/versioning-policy/) — package semver, release stages, deprecations, and breaking changes.

Extension points are a plugin's public API. Always check documentation matching your Backstage release, clearly publish the API release stage, and test real modules before promoting contracts to production.
