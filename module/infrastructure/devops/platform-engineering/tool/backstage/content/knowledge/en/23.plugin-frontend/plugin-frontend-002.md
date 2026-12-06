# Scaffolding a Plugin Package and Dependency Boundaries

## Lesson Objectives

After this lesson, you will be able to:

- Explain why Backstage plugins are organized as separate packages in a Yarn workspace.
- Choose the right CLI template to scaffold a frontend plugin for the New Frontend System or Legacy Frontend System.
- Initialize a plugin package with a clear ID, package name, and source structure.
- Understand the roles of `package.json`, `backstage.role`, `backstage.pluginId`, and the public entry point.
- Partition source code across frontend plugin, backend plugin, React library, Node library, and common library packages.
- Design a dependency graph without circular dependencies or cross-boundary plugin imports.
- Register the package in the workspace, run the plugin standalone, and verify it inside the DEVOPS_BACKSTAGE app.

## 1. Why Organize Plugins as Packages?

Backstage is built from composable packages. An application consists of a frontend app, a backend, and multiple plugins. Each plugin encapsulates a group of capabilities that can be developed, tested, upgraded, and distributed independently.

For example, in DEVOPS_BACKSTAGE, the Platform Engineering team might build a runbooks plugin to:

- Search and open runbooks by service or environment.
- Display operational procedures on Software Catalog entity pages.
- Fetch data from internal APIs through the backend.
- Share data types and clients across frontend plugins, backend plugins, or other plugins.

If all code sits inside a single app directory, UI components, API clients, server routes, and data types easily become coupled. As a plugin grows, a change in one place can force the whole app to rebuild and retest. Separate packages create clear boundaries so teams can reuse or publish functionality without dragging along unnecessary internal code.

A plugin does not have to include all of frontend, backend, and every library type. Start with the minimum number of packages needed. Only split out a library when code needs to be shared or becomes a public API for other plugins.

## 2. Identifying the Plugin Type Before Scaffolding

Before running the CLI, determine where the feature will run and which data sources it needs to access.

| Form | Execution environment | When appropriate |
| --- | --- | --- |
| Standalone frontend plugin | Browser | Static informational pages or UIs that do not require a dedicated backend. |
| Frontend + backend plugin | Browser and Backstage backend | Need to call internal APIs, protect credentials, aggregate data, or run server-side logic. |
| Frontend plugin using an existing backend plugin | Browser and existing backend | Want to consume Catalog, Scaffolder, Search, or an existing API plugin. |
| Frontend module | Inside another frontend plugin | Adding extensions to an existing plugin rather than creating a new standalone plugin. |

For example, a page displaying a static list of runbooks may only need a frontend plugin. If it needs to query a runbook management system using an API key, place the API call in a backend plugin; the frontend calls the Backstage API instead of shipping secrets to the browser.

## 3. Creating a Package with the Backstage CLI

### 3.1. Using the New Frontend System Template

In the Backstage workspace, run the command from the root directory:

```bash
yarn new --select frontend-plugin --option pluginId=runbooks
```

The CLI creates a package named roughly `@internal/plugin-runbooks` and a directory `plugins/runbooks`. The exact package name depends on `backstage.cli.new.globals` settings in root `package.json`, such as `namePrefix` and `namePluginInfix`.

If you prefer choosing via an interactive menu, run:

```bash
yarn new
```

Then select the `frontend-plugin` template and enter the plugin ID. Plugin IDs should be short, lowercase, and hyphen-separated when containing multiple words, such as `service-health` or `deployment-insights`.

The Backstage CLI provides dedicated templates:

| Template | Purpose |
| --- | --- |
| `frontend-plugin` | Frontend plugin for the New Frontend System. |
| `legacy-frontend-plugin` | Frontend plugin for the Legacy Frontend System. |
| `frontend-plugin-module` | Module adding functionality to an existing frontend plugin. |
| `backend-plugin` | Standalone backend plugin. |
| `backend-plugin-module` | Module extending an existing backend plugin. |
| `plugin-web-library` | Shared frontend library across plugins. |
| `plugin-node-library` | Shared Node.js library across plugins. |
| `plugin-common-library` | Shared isomorphic library running on both frontend and backend. |

Do not pick `legacy-frontend-plugin` for a new project just because the name or template feels familiar. The legacy template uses old wiring mechanisms and requires the corresponding legacy frontend APIs.

### 3.2. Plugin Name vs. Package Name

A Plugin ID and package name are related but serve different purposes:

- Plugin ID uniquely identifies a plugin within a Backstage app.
- Package name is the identifier in the npm/Yarn workspace.
- Package role tells the Backstage CLI what role that package plays.

For example, plugin ID `runbooks` can use the following packages:

| Role | Illustrative package name |
| --- | --- |
| Frontend plugin | `@internal/plugin-runbooks` |
| Backend plugin | `@internal/plugin-runbooks-backend` |
| React library | `@internal/plugin-runbooks-react` |
| Node library | `@internal/plugin-runbooks-node` |
| Common library | `@internal/plugin-runbooks-common` |
| Optional frontend module | `@internal/plugin-runbooks-module-<name>` |
| Optional backend module | `@internal/plugin-runbooks-backend-module-<name>` |

Packages belonging to the same plugin should share the same prefix and plugin ID. For published packages, pick your organization's scope and follow Backstage package naming conventions.

### 3.3. Configuring Prefixes When Scaffolding

Root `package.json` can configure package names generated by the CLI:

```json
{
  "name": "root",
  "backstage": {
    "cli": {
      "new": {
        "globals": {
          "namePrefix": "@acme/",
          "namePluginInfix": "backstage-plugin-"
        }
      }
    }
  }
}
```

With this configuration, the frontend package for the `runbooks` plugin can be named `@acme/backstage-plugin-runbooks`. Use a consistent prefix across packages published by your organization.

## 4. Frontend Package Structure

After scaffolding, the structure looks roughly like:

```text
plugins/
└── runbooks/
    ├── dev/
    │   └── index.tsx
    ├── src/
    │   ├── components/
    │   │   ├── RunbooksPage/
    │   │   └── RunbookList/
    │   ├── plugin.tsx
    │   ├── routes.ts
    │   ├── plugin.test.ts
    │   └── index.ts
    ├── package.json
    ├── README.md
    └── ...
```

Key files:

| File/directory | Responsibility |
| --- | --- |
| `src/plugin.tsx` | Declares the frontend plugin and the extensions it provides. |
| `src/routes.ts` | Declares route references to prevent circular dependencies between pages and plugins. |
| `src/index.ts` | Public entry point, exporting the default plugin instance. |
| `src/components/` | Pages, cards, hooks, and internal components. |
| `src/plugin.test.ts` | Verifies the plugin and extensions initialize properly. |
| `dev/index.tsx` | Minimal app for running the plugin standalone during development. |
| `package.json` | Package name, role, dependencies, scripts, and metadata. |

### 4.1. Declaring Route References

In `src/routes.ts`:

```ts
import { createRouteRef } from '@backstage/frontend-plugin-api';

export const rootRouteRef = createRouteRef();
```

A route reference is a route identifier in the frontend system. A plugin can publish this route so the app or other plugins can link to it without hard-coding internal URLs.

### 4.2. Creating the Plugin Instance

In `src/plugin.tsx`:

```tsx
import {
  createFrontendPlugin,
  PageBlueprint,
} from '@backstage/frontend-plugin-api';
import { rootRouteRef } from './routes';

const runbooksPage = PageBlueprint.make({
  params: {
    routeRef: rootRouteRef,
    path: '/runbooks',
    title: 'Runbooks',
    loader: () =>
      import('./components/RunbooksPage').then(m => <m.RunbooksPage />),
  },
});

export const runbooksPlugin = createFrontendPlugin({
  pluginId: 'runbooks',
  extensions: [runbooksPage],
  routes: {
    root: rootRouteRef,
  },
});
```

The plugin instance is created with `createFrontendPlugin`. The page extension is created via `PageBlueprint`; the component is dynamically loaded with `import()` to keep page code in a separate chunk.

Plugin IDs use kebab-case. Exported variable names should use camelCase with a `Plugin` suffix, e.g. `runbooksPlugin`.

### 4.3. Publishing the Plugin via the Entry Point

In `src/index.ts`:

```ts
export { runbooksPlugin as default } from './plugin';
```

The frontend plugin instance must be the default export of the package. This allows feature discovery to recognize the plugin without requiring the app to import directly from an internal file.

Do not export individual extensions as public API if they are purely implementation details. Extensions can be accessed through the plugin instance and extension ID.

### 4.4. Running the Plugin Standalone

In `dev/index.tsx`:

```tsx
import { createDevApp } from '@backstage/frontend-dev-utils';
import runbooksPlugin from '../src';

createDevApp({
  features: [runbooksPlugin],
});
```

The `dev/` directory creates a small app loading only the plugin under development. When you need extra plugins or mock APIs for testing, pass those features into `features` or configure appropriate route bindings.

## 5. package.json and Backstage Metadata

Each package has its own `package.json`. Beyond standard npm metadata, Backstage uses the `backstage` field to recognize the package's role and relationships.

Abbreviated example for a frontend plugin:

```json
{
  "name": "@internal/plugin-runbooks",
  "version": "0.1.0",
  "main": "src/index.ts",
  "backstage": {
    "role": "frontend-plugin",
    "pluginId": "runbooks"
  },
  "scripts": {
    "start": "backstage-cli package start",
    "build": "backstage-cli package build",
    "lint": "backstage-cli package lint",
    "test": "backstage-cli package test"
  }
}
```

Key fields:

| Field | Meaning |
| --- | --- |
| `name` | Package name in the npm/Yarn workspace. |
| `main` | Entry point in the workspace; standard Backstage packages usually point to source, e.g. `src/index.ts`. |
| `backstage.role` | Package role, `frontend-plugin` in this example. |
| `backstage.pluginId` | Plugin ID matching the ID passed to `createFrontendPlugin`. |
| `scripts` | `start`, `build`, `lint`, and `test` commands provided by the Backstage CLI. |

The Backstage CLI uses the package role to choose appropriate build, test, and lint configurations. Do not omit `backstage.role` or invent a custom role outside the supported list.

### 5.1. Common Package Roles

| Role | Used for |
| --- | --- |
| `frontend` | Bundled frontend application. |
| `backend` | Bundled backend application. |
| `frontend-plugin` | Frontend plugin. |
| `backend-plugin` | Backend plugin. |
| `frontend-plugin-module` | Module extending a frontend plugin. |
| `backend-plugin-module` | Module extending a backend plugin. |
| `web-library` | Library used in a browser environment. |
| `node-library` | Library for Node.js. |
| `common-library` | Isomorphic library running on both frontend and backend. |

The role must accurately describe the execution environment. For example, a package containing React components must not declare `node-library`; a common package must not import React or Node-only modules.

### 5.2. Entry Points and Exports

Within the workspace, `main` and entry point fields typically point to source files. When preparing for publication, the Backstage CLI rewrites these paths to point to built outputs.

The `exports` field controls public package paths, including subpath exports. Only expose entry points that consumers need to use. Prevent other packages from importing directly from internal paths like `src/components/RunbooksPage`.

`sideEffects` can be set to `false` for frontend packages without global side effects so bundlers can tree-shake unused code. If a package registers global listeners or executes side effects on import, declare it accurately.

### 5.3. Public API and Release Stages

Only publish APIs that your team is ready to maintain compatibility for:

- Stable exports can live in the main entry point.
- Beta or alpha exports must be tagged with their release stage and accessed via corresponding subpaths per Backstage conventions.
- Do not export internal extensions or plugin-internal helpers if there is no reuse requirement.

For a frontend plugin, the package entry point usually exports only a default plugin instance. For a library package, the entry point exports the types, clients, hooks, or components that other plugins are permitted to use.

## 6. Packages in a Yarn Workspace

Backstage projects are typically monorepos using Yarn workspaces. Each package has its own `package.json` while being managed in the same workspace and sharing a lockfile.

When running `yarn new`, the CLI creates the package under `plugins/`, adds it to the workspace according to project layout, and may update app or backend dependencies depending on the template.

For a frontend plugin, verify:

1. The package directory was created under `plugins/runbooks`.
2. The root workspace recognizes the new package.
3. `packages/app/package.json` has a dependency on the frontend package when the template requires direct registration.
4. App feature discovery configuration allows automatic plugin loading if the project uses that mechanism.

In the New Frontend System, feature discovery is enabled on new apps. Example configuration:

```yaml
app:
  packages: all
```

When feature discovery is active, the app automatically discovers frontend plugins from the app package's dependencies. If discovery is not enabled in the project, register the plugin according to the frontend setup of your version.

### 6.1. Installing a Plugin into the App

For an existing or published package, add the dependency to the app:

```bash
yarn --cwd packages/app add @internal/plugin-runbooks
```

In a monorepo, Yarn links the local workspace package when the package name matches. Do not add a frontend plugin to the backend package; install each plugin in its respective app or backend entry point.

### 6.2. Adding a Backend Package

If the plugin requires its own backend, create the backend package using the template:

```bash
yarn new --select backend-plugin --option pluginId=runbooks
```

The backend package is usually placed at `plugins/runbooks-backend` with role `backend-plugin`. The CLI may add the dependency to `packages/backend` and register the plugin in the backend entry point.

A backend plugin is a separate package. The frontend does not directly import code from the backend package; the frontend calls HTTP APIs exposed by the backend.

## 7. Dependency Boundaries Between Packages

A large plugin may consist of up to five core packages. Each package has its own runtime scope:

| Package | Contents | Appropriate consumers |
| --- | --- | --- |
| Frontend plugin | Pages, extensions, routes, UI, and browser-side orchestration logic. | Backstage app. |
| React library (`-react`) | Shared hooks, components, React contexts, and UI APIs. | Other frontend plugins. |
| Backend plugin | Routes, services, database access, and server-side logic. | Backstage backend. |
| Node library (`-node`) | Reusable API clients, Node helpers, and backend logic. | Other backend plugins or backend modules. |
| Common library (`-common`) | Environment-agnostic types, schemas, models, and pure functions. | Frontend, backend, and other libraries. |

Library packages `-react`, `-node`, and `-common` provide public interfaces for other plugins to extend or integrate with.

### 7.1. Recommended Dependency Diagram

```mermaid
flowchart TD
    APP[Backstage app] --> FE[Frontend plugin]
    FE --> REACT[React library]
    FE --> COMMON[Common library]
    REACT --> COMMON
    BACKEND[Backstage backend] --> BE[Backend plugin]
    BE --> NODE[Node library]
    BE --> COMMON
    NODE --> COMMON
    OTHERFE[Other frontend plugin] --> REACT
    OTHERBE[Other backend plugin] --> NODE
```

The diagram shows conceptual boundaries. A package should only depend on packages its runtime can execute. A common library must not pull React, DOM APIs, or Node-only modules into its dependency graph.

### 7.2. When to Keep Code in the Main Package?

Keep code in the frontend plugin or backend plugin if only that plugin uses it. Only split into a library when:

- Another plugin needs to import that API.
- Multiple packages within the same plugin need to share it.
- You want to provide a stable contract for external integrators.
- You need to cleanly separate web-dependent, Node-dependent, and shared code.

Do not extract every helper into a separate package from day one. Each new package increases version management, build, test, and public API maintenance overhead.

### 7.3. Do Not Import Implementation Packages of Other Plugins

Do not directly import from the frontend or backend implementation package of another plugin to reuse components, services, or internal files. Recommended integration patterns:

- Frontend plugins share components or hooks through a `-react` package.
- Backend plugins share API clients or helpers through a `-node` package.
- Shared types and models belong in `-common`.
- Two backend plugins exchange data via API/network contracts, not by calling each other's internal code.

This rule keeps plugins independent and reduces coupling to implementation details that may change without notice.

### 7.4. Dependency Matrix

| Source package | May depend on | Avoid depending on |
| --- | --- | --- |
| Frontend plugin | Frontend core, React library, common library, and web libraries. | Backend plugin, Node library, and Node-only packages. |
| React library | Web libraries and common library. | Backend plugin, Node library, and Node-only packages. |
| Backend plugin | Backend core, Node library, common library, and Node libraries. | Frontend plugin, React library, and browser-only packages. |
| Node library | Node libraries and common library. | Frontend plugin, React library, and browser-only packages. |
| Common library | Common libraries and isomorphic dependencies. | Frontend/backend plugins, React library, Node library, and runtime-specific APIs. |

These are architectural rules for runtime dependencies. Test setups may need extra dev dependencies to construct test environments, but those dependencies must not become runtime imports.

## 8. Frontend and Backend Communicate via API Contracts

Frontend plugins run in the browser. Backend plugins run in Node.js and can access databases, credentials, or internal systems under server privileges. The two environments have distinct security and runtime boundaries.

When a plugin needs data from an external system:

1. The frontend calls the Backstage backend API.
2. The backend authenticates the user or service identity by design.
3. The backend calls internal/provider APIs and keeps credentials on the server.
4. The backend returns a normalized response to the frontend.

Do not import a backend plugin into a frontend plugin to call functions directly. Do not place API tokens in frontend configuration or browser bundles.

### 8.1. Separate Package for Backend Plugins

Package layout example:

```text
plugins/
├── runbooks/
├── runbooks-backend/
├── runbooks-react/
├── runbooks-node/
└── runbooks-common/
```

Backend plugins typically use `createBackendPlugin` and share the same `pluginId`, without the `-backend` suffix:

```ts
import { createBackendPlugin } from '@backstage/backend-plugin-api';

export const runbooksBackend = createBackendPlugin({
  pluginId: 'runbooks',
  register(env) {
    // Register routers, services, and backend dependencies.
  },
});
```

The public entry point of the backend package exports the backend feature according to the CLI-scaffolded structure. When the app uses the New Backend System, the backend package is added to the backend entry point per the template instructions.

### 8.2. Common Library as a Shared Contract

If both frontend and backend need to understand a Runbook structure, put the types/schemas in the common package:

```ts
export type RunbookSummary = {
  id: string;
  title: string;
  serviceRef: string;
  severity: 'low' | 'medium' | 'high';
};
```

The common package must not import React, Express, Node filesystem APIs, database drivers, or browser APIs. Only place types, validation schemas, and pure functions that work in both environments.

### 8.3. Node Library and React Library

The Node library contains reusable backend logic, such as clients calling a Runbook API, mappers, or pagination helpers. The React library contains components, hooks, and UI abstractions usable by multiple frontend plugins.

If only the runbooks backend plugin uses an API client, keep the client inside the backend package. Only extract it to a Node library when other backend plugins need it or when exposing that API to consumers.

## 9. Managing Dependencies Across Boundaries

### 9.1. dependencies and devDependencies

Classify packages by when they are needed:

| Group | Used for | Examples |
| --- | --- | --- |
| `dependencies` | Imported when the package runs or is used by consumers. | Frontend plugin API, UI libraries, runtime clients. |
| `devDependencies` | Only needed for development, linting, testing, or building the package. | Backstage CLI, Jest, TypeScript types, and test utilities. |
| `peerDependencies` | Declares packages that consumers must provide compatibly when designed as peers. | Certain framework/library dependencies per package templates. |

Do not add the Backstage CLI to runtime dependencies. The CLI is a development/build tool and must remain a development dependency.

To avoid conflicts, keep the template-generated dependency configuration as a starting point. When adding libraries, run Yarn in the right workspace/package and check the dependency graph afterward.

### 9.2. Placing Packages in the Right Workspace

Example adding a UI library to a frontend package:

```bash
yarn workspace @internal/plugin-runbooks add @backstage/ui
```

Adding a test-only library as a development dependency:

```bash
yarn workspace @internal/plugin-runbooks add -D @testing-library/react
```

Exact commands depend on the workspace package manager and setup. Use the exact package name from `package.json`; do not add a dependency to the root package if only one plugin uses it.

### 9.3. Avoiding Circular Dependencies

Incorrect examples:

```text
frontend plugin -> backend plugin
backend plugin  -> frontend plugin
common library  -> frontend plugin
common library  -> node library
```

Correct examples:

```text
frontend plugin -> react library -> common library
backend plugin  -> node library  -> common library
frontend plugin ----------------> common library
backend plugin  ----------------> common library
```

The common library sits at the bottom of the dependency graph. It knows nothing about which components consume it and contains no environment-specific logic.

## 10. Version Compatibility and Release Stages

Backstage publishes an umbrella release containing multiple verified compatible packages. Individual npm package versions may still differ from the Backstage release number, so do not infer package versions solely from the app release number.

Compatibility rules to remember:

- Packages in the same App Core group within a frontend/backend setup must share the same Backstage release.
- App Core must be at the same release as or newer than the Plugin Core used by the app.
- Plugin Core and Library packages of the same plugin must be on the same Backstage release.
- Matching frontend and backend plugins must be on the same release; when deploying updates, the backend must be deployed before or alongside the frontend.
- Plugin Core and Library packages can be on an older release than App Core; duplicate installations of certain library packages may also be supported.

### 10.1. Updating Versions

The Backstage CLI provides a command to update Backstage packages:

```bash
yarn backstage-cli versions:bump
```

This command updates packages along the default release line. To try the next release line, the CLI offers dedicated options; only use them if your team intentionally accepts prerelease compatibility risks.

If the workspace uses the Backstage Yarn plugin, Backstage package dependencies can use the `backstage:^` range resolved against `backstage.json`. Do not apply this syntax if the workspace does not have the plugin and corresponding configuration installed.

### 10.2. Alpha, Beta, and Public Exports

Backstage marks the stability level of each export:

| Release stage | Meaning | Usage |
| --- | --- | --- |
| `@public` | Stable API, usable from the main entry point. | Import from the main package entry point. |
| `@beta` | Experimental API under controlled evolution. | Import from the release-stage subpath. |
| `@alpha` | Unstable API, subject to breaking changes. | Import from the `/alpha` subpath. |

Do not expose alpha APIs in your package's public API unless you accept the upgrade cost when Backstage changes. If an alpha export is necessary, document its scope and re-verify on release upgrades.

## 11. Metadata for Published Packages

Internal packages running only within the workspace can start with minimal CLI-generated metadata. When publishing to the npm registry or an internal registry, complete the package metadata and public exports.

Backstage fields that may be required:

| Field | Applies to | Meaning |
| --- | --- | --- |
| `backstage.role` | All Backstage packages | Role of the package. |
| `backstage.pluginId` | Packages belonging to a plugin | Corresponding plugin ID. |
| `backstage.pluginPackages` | Main plugin package | List of packages belonging to the same plugin, excluding modules. |
| `backstage.pluginPackage` | Module package | The plugin package that the module extends. |
| `backstage.features` | Packages exposing features | Subpath exports and feature types provided by the package. |

Some fields are automatically populated by the CLI during prepack/fix workflows; do not fill them manually if the CLI can infer them accurately.

### 11.1. Checking Metadata Before Publishing

In root `package.json`, many workspaces configure a script:

```json
{
  "scripts": {
    "fix": "backstage-cli repo fix --publish"
  }
}
```

Then run:

```bash
yarn fix
yarn fix --check
```

`yarn fix` adds or updates metadata the CLI can infer. `yarn fix --check` is used in CI to detect packages missing required metadata.

`backstage-cli package prepack` also validates and prepares a package prior to packing. Follow your workspace's release process instead of publishing a package solely because the app runs locally.

## 12. Developing, Verifying, and Integrating a Plugin

### 12.1. Running the Plugin Standalone

From the package directory:

```bash
cd plugins/runbooks
yarn start
```

The CLI runs a dev server using `dev/index.tsx` with hot reload support. This suits developing pages/components without booting the entire portal.

### 12.2. Running the Full Backstage App

From the root workspace, run the app using your project script:

```bash
yarn start
```

If the plugin has been added to the app and feature discovery is active, open the path declared by `PageBlueprint`, such as `http://localhost:3000/runbooks`.

If the plugin does not appear:

1. Check the app package dependencies.
2. Verify the plugin package has `backstage.role: frontend-plugin` and the correct `backstage.pluginId`.
3. Check app feature discovery and `app.packages`.
4. Verify the default export in `src/index.ts`.
5. Inspect build/dev server logs and import errors.

### 12.3. Verifying the Package

Run package scripts:

```bash
yarn workspace @internal/plugin-runbooks lint
yarn workspace @internal/plugin-runbooks test
yarn workspace @internal/plugin-runbooks build
```

Run workspace-wide TypeScript type checking with the configured root script:

```bash
yarn tsc:full
```

Script names may differ across workspaces. Use the actual scripts scaffolded and used in your project's CI. The goal is to validate both the standalone package and the full workspace dependency graph before integration.

### 12.4. What to Check in a Pull Request

- Plugin ID and package name follow conventions.
- Package role and `pluginId` are declared accurately.
- Frontend packages do not import backend packages or Node-only modules.
- Backend packages do not import React or browser-only modules.
- Common libraries do not import frontend/backend dependencies.
- Other packages only import public entry points/library APIs, not internal files.
- Runtime and dev dependencies are properly categorized.
- Route references, page extensions, and default exports are verified.
- Backstage and plugin package versions comply with the skew policy.
- README documents capabilities, installation, configuration, and known limitations.

## 13. Choosing a Package Layout for DEVOPS_BACKSTAGE

Suppose the Platform Engineering team builds a Runbooks plugin. You can start with a single frontend package if runbook data is static or read from an existing plugin API. When a custom API and shared logic are needed, expand into these packages:

```text
plugins/
├── runbooks/
│   ├── src/                 # Frontend plugin and extensions
│   └── package.json
├── runbooks-backend/
│   ├── src/                 # Routers and backend services
│   └── package.json
├── runbooks-react/
│   ├── src/                 # Shared hooks and components
│   └── package.json
├── runbooks-node/
│   ├── src/                 # API clients and Node helpers
│   └── package.json
└── runbooks-common/
    ├── src/                 # Shared types, schemas, and models
    └── package.json
```

You do not need to create all five packages up front. Develop the frontend plugin first, then split out backend, React library, Node library, or common library packages when real consumers exist.

### 13.1. Code Placement Decision Table

| Question | Where to place code |
| --- | --- |
| Is the component used only on this page? | Frontend plugin. |
| Do multiple frontend plugins share hooks/components? | React library. |
| Does only this backend plugin call an external API? | Backend plugin. |
| Do multiple backend plugins need the same API client? | Node library. |
| Do frontend and backend share types/schemas? | Common library. |
| Need to add an optional feature to an existing plugin? | Frontend module or backend module. |

### 13.2. Adding a Module Instead of Creating a New Plugin

If you want to add an optional piece of functionality to an existing plugin, use a module template:

```bash
yarn new --select frontend-plugin-module
```

Or:

```bash
yarn new --select backend-plugin-module
```

A module attaches to the target plugin's plugin ID and has its own module ID. It is installed alongside the plugin it extends. Modules are not standalone plugins and should not replace API-sharing library packages.

## 14. Troubleshooting

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| CLI lacks `frontend-plugin` template | Outdated Backstage CLI or overridden template config. | Check CLI version and `backstage.cli.new.templates` configuration. |
| Generated plugin uses legacy frontend APIs | Accidentally selected `legacy-frontend-plugin`. | Scaffold with `frontend-plugin` or migrate wiring to the New Frontend System. |
| App does not discover the plugin | Dependency missing from app package or feature discovery disabled. | Check `packages/app/package.json` and `app.packages`. |
| Duplicate Plugin ID | Two packages in the same app share a `pluginId`. | Choose a unique ID in the app and align package names. |
| Plugin not recognized as a Backstage package | Missing `backstage.role` or wrong role. | Add the right role per template and run `repo fix`. |
| Plugin not exported when importing package | `src/index.ts` lacks default export of the plugin instance. | Declare the default export at the public entry point. |
| Internal import works locally but fails when published | Consumer imports a path absent from `exports`. | Only import declared public entry points/subpaths. |
| Frontend build errors on Node modules | Frontend imports a `node-library` or backend package. | Move Node-only code to backend/node library. |
| Backend build errors on `window`/`document`/React | Backend imports browser-dependent code. | Move UI to frontend/react library. |
| Common package fails in one runtime | Common library depends on Node- or browser-specific APIs. | Keep common to types/schemas/pure functions; move runtime logic to the right library. |
| Dependency graph has a cycle | Packages cross-import or common knows about frontend/backend. | Redesign unidirectional dependencies and use API contracts. |
| Package role causes CLI to pick wrong build/test config | Declared role mismatches package contents. | Pick the right `frontend-plugin`, `backend-plugin`, `web-library`, `node-library`, or `common-library` role. |
| Plugin and backend plugin incompatible | Two packages are on different Backstage releases. | Align releases per skew policy; deploy backend before or with frontend. |
| Publish fails at prepack | Missing `pluginId`, `pluginPackages`, `exports`, or other metadata. | Run `backstage-cli repo fix --publish` and verify with `prepack`. |
| Package using alpha API breaks after upgrade | Alpha exports changed between releases. | Check changelogs/API reports and replace with public APIs where possible. |

## 15. Practice Lab: Initializing the Runbooks Frontend Plugin

### Scenario

DEVOPS_BACKSTAGE needs a Runbooks page for developers to find incident response guides per service. Create a frontend plugin with ID `runbooks` using the New Frontend System and define package boundaries in case a backend API is needed later.

### Step 1. Scaffold the Plugin

Run from the root Backstage workspace:

```bash
yarn new --select frontend-plugin --option pluginId=runbooks
```

Inspect the `plugins/runbooks` directory and the files created by the CLI.

### Step 2. Verify Package Metadata

- Package name follows workspace scope.
- Role is `frontend-plugin`.
- Plugin ID is `runbooks`.
- Entry point points to `src/index.ts`.
- `start`, `build`, `lint`, and `test` scripts are present.

### Step 3. Declare the Page Extension

- Create a route reference in `routes.ts`.
- Create `PageBlueprint` in `plugin.tsx`.
- Set path `/runbooks`.
- Load the `RunbooksPage` component via dynamic import.
- Export the plugin instance as default in `src/index.ts`.

### Step 4. Run the Plugin

Start the standalone dev server, open the page, and confirm the route works. Then install the plugin into the app and verify feature discovery picks it up.

### Step 5. Design the Expansion Path

Suppose Runbooks needs to read an internal API requiring credentials:

- The frontend plugin calls only the Backstage API.
- The backend plugin calls the Runbook API and keeps credentials on the server.
- The common library defines `RunbookSummary`.
- A Node library is only created when the API client needs to be shared.
- A React library is only created when components/hooks need to be used across multiple frontend plugins.

### Completion Criteria

- [ ] Selected the `frontend-plugin` template properly.
- [ ] Plugin ID is unique and uses kebab-case.
- [ ] Package has accurate `role` and `pluginId`.
- [ ] Frontend plugin instance is the default export.
- [ ] Page extension and route reference work.
- [ ] Plugin runs standalone in the dev server.
- [ ] Plugin is discovered in the app or registered via the workspace mechanism.
- [ ] Frontend does not depend on the backend package.
- [ ] Common library does not depend on React or Node-only APIs.
- [ ] Understand when a backend plugin, React library, Node library, or common library is needed.

### Self-Check Questions

**1. Why are Backstage plugins organized into separate packages?**

To isolate functionality, manage dependencies, reuse code, test, and publish independently.

**2. When should you choose `frontend-plugin` vs. `legacy-frontend-plugin`?**

Choose `frontend-plugin` for the New Frontend System. Only choose `legacy-frontend-plugin` when the application still uses the Legacy Frontend System.

**3. How do `backstage.role` and `backstage.pluginId` differ?**

Role describes the package type for the build system. Plugin ID identifies the plugin the package belongs to and must match the ID passed to `createFrontendPlugin`/`createBackendPlugin`.

**4. Why doesn't the frontend import the backend plugin?**

The two packages run in different runtimes. The frontend needs to communicate with the backend via HTTP/API contracts rather than directly sharing server code.

**5. When is a common library needed?**

When frontend and backend need to share environment-agnostic types, schemas, or pure functions.

**6. Why shouldn't every helper be placed in a library package?**

Each package adds version management, build, test, and public API overhead. Only split when there is a real sharing need.

**7. Why must the Backstage skew policy be followed?**

Packages are tested together per release group. Mismatched versions violating the rules can cause runtime errors or type incompatibilities.

**8. Which tool checks package metadata before publishing?**

The Backstage CLI provides `repo fix --publish` and `package prepack` to populate and verify metadata before release.

## References

- [Backstage — Scaffolding a Frontend Plugin](https://backstage.io/docs/golden-path/plugins/frontend/first-steps/): scaffolding a frontend package via CLI, directory structure, entry points, and verifying the plugin.
- [Backstage — CLI Templates](https://backstage.io/docs/tooling/cli/templates/): `frontend-plugin`, `legacy-frontend-plugin`, `backend-plugin`, and library package templates.
- [Backstage — Frontend Plugins](https://backstage.io/docs/frontend-system/architecture/plugins/): `createFrontendPlugin`, plugin IDs, extensions, routes, and default exports.
- [Backstage — Building Frontend Plugins](https://backstage.io/docs/frontend-system/building-plugins/): `PageBlueprint`, routes, dev server, and Utility APIs.
- [Backstage — Package Metadata](https://backstage.io/docs/tooling/package-metadata/): package names, entry points, `backstage.role`, `pluginId`, exports, and publish metadata.
- [Backstage — Architecture Overview](https://backstage.io/docs/next/overview/architecture-overview/): app/backend entry points, plugin package architecture, and frontend/backend/common boundaries.
- [Backstage — Build System](https://backstage.io/docs/tooling/cli/build-system/): package roles, scripts, build, lint, test, and development flow.
- [Backstage — Release & Versioning Policy](https://backstage.io/docs/overview/versioning-policy/): Backstage releases, package skew policy, and release stages.
- [Backstage — Keeping Backstage Updated](https://backstage.io/docs/getting-started/keeping-backstage-updated/): `versions:bump`, Yarn plugin, and handling dependency mismatches.

## Conclusion

Properly initializing a Backstage plugin starts with choosing the right template and plugin ID, then letting the CLI scaffold the package in the workspace. A frontend plugin exposes a plugin instance as its default entry point; package metadata defines its role and plugin ID so Backstage tooling handles it accurately. As the plugin expands, frontend, backend, React library, Node library, and common library packages must preserve unidirectional dependencies by runtime. Only split packages when there is a clear reuse or public API need. Following naming conventions, exports, package roles, and the skew policy enables DEVOPS_BACKSTAGE to develop plugins independently while remaining compatible with the platform.
