# Checking Which Frontend and Backend Systems a Plugin Supports

## Learning Objectives

After this lesson in the **Plugin Ecosystem** chapter, you will be able to:

1. Distinguish frontend plugins, backend plugins, full-stack plugins, and extension modules.
2. Determine whether a plugin supports the legacy frontend system, new frontend system, legacy backend system, or new backend system.
3. Read `package.json`, `backstage.json`, peer dependencies, exports, and changelogs to assess compatibility.
4. Check which Backstage version a plugin has been tested against.
5. Understand the roles of `createFrontendPlugin`, `createBackendPlugin`, `createBackendModule`, and compatibility wrappers.
6. Distinguish compatibility with the Backstage framework from compatibility with the external system the plugin integrates with.
7. Build a testing matrix before introducing a plugin into a production portal.

In the **DEVOPS_BACKSTAGE** module, the plugin ecosystem connects the Software Catalog, TechDocs, CI/CD, Kubernetes, observability, security, and internal services. A plugin may provide UI, backend APIs, or both. When selecting a plugin, the Platform team needs to know precisely which frontend and backend systems it supports, which Backstage release it is compatible with, and which additional components must be installed.

Crucially, frontend and backend compatibility are two independent axes. A plugin might run on the new frontend system while its backend still needs a compatibility wrapper; another plugin might have migrated its backend to the new system while its UI still only supports the legacy frontend. Therefore, you cannot conclude a plugin is fully compatible solely from its package name or a single version line in its README.

## 1. What Parts Make Up a Backstage Plugin?

Backstage splits an application into a frontend app, backend services, and add-on plugins. The frontend renders pages, navigation, cards, and interactive components. The backend executes business logic, accesses data, authenticates with external services, and exposes APIs. A plugin can live on one side or span both.

```mermaid
flowchart TB
  APP["Backstage application"]
  subgraph FE["Frontend"]
    FECORE["Frontend app / extension tree"]
    FEP["Frontend plugin"]
    FEUI["Pages, routes, cards, APIs"]
    FECORE --> FEP --> FEUI
  end
  subgraph BE["Backend"]
    BEAPP["Backend instance"]
    BEP["Backend plugin"]
    BEM["Backend module"]
    API["HTTP API / services"]
    BEAPP --> BEP --> API
    BEAPP --> BEM
    BEM -->|"extension point"| BEP
  end
  EXT["External system<br/>Git, CI/CD, Kubernetes, cloud"]
  APP --> FECORE
  APP --> BEAPP
  API <--> EXT
  FEUI -->|"HTTP request"| API
```

A logical plugin can be published across multiple packages:

| Package suffix | Role | Where is it typically installed? |
| --- | --- | --- |
| `plugin-<id>` | Main frontend code | `packages/app` |
| `plugin-<id>-backend` | Main backend plugin | `packages/backend` |
| `plugin-<id>-react` | Shared components, hooks, and utilities for frontend | Dependency of frontend plugins |
| `plugin-<id>-node` | Shared utilities for backend plugins/modules | Dependency of backend packages |
| `plugin-<id>-common` | Models, types, and utilities usable in both frontend/backend | Shared dependency |
| `plugin-<id>-module-<name>` | Frontend plugin extension module | `packages/app` |
| `plugin-<id>-backend-module-<name>` | Backend plugin extension module | `packages/backend` |

Not every plugin has all of the packages above. For instance, a plugin displaying only static data may need no backend; a module adding a Catalog Entity Provider may only have a backend module without a dedicated UI page.

### Identifying Plugin Types by Package

Examples:

- `@backstage/plugin-catalog` is the Catalog frontend package.
- `@backstage/plugin-catalog-backend` is the backend plugin.
- `@backstage/plugin-catalog-backend-module-github` is a module adding GitHub entity ingestion to the Catalog backend.
- `@backstage/plugin-catalog-react` contains shared React components for Catalog-related UI parts.

The package name is an initial clue, not final proof. Inspect `package.json`, the README, and installation docs to confirm whether a package is actually a frontend plugin, backend plugin, or module.

## 2. Two Compatibility Axes to Check

Backstage has a legacy frontend system and a new frontend system; the backend also has a legacy system and a new system. When evaluating a plugin, record results separately for each axis.

### Frontend System

| Frontend system | Code indicators | Common integration pattern |
| --- | --- | --- |
| Legacy frontend system | `createPlugin` from `@backstage/core-plugin-api`, `createRoutableExtension`, `RouteRef`, `FlatRoutes` | Import component/plugin and declare routes in the app |
| New frontend system | `createFrontendPlugin` from `@backstage/frontend-plugin-api`, extension blueprints, `PageBlueprint` | Install feature via feature discovery or `features` in `createApp` |

The new frontend system models pages, routes, APIs, and UI elements as extensions. New plugins are created with `createFrontendPlugin`; legacy plugins typically use `createPlugin` and old-style extensions.

For plugins published for use across multiple Backstage apps, migration docs recommend keeping the legacy entry point while adding support for the new frontend system, often via an `/alpha` subpath during the transition period. Internal plugins used by only one app may choose to migrate completely if compatibility with other apps is not needed.

### Backend System

| Backend system | Code indicators | Common integration pattern |
| --- | --- | --- |
| Legacy backend system | `createPlugin`, `createRouter`, `PluginEnvironment`, router factory | Backend manually imports routers and wires dependencies |
| New backend system | `createBackendPlugin`, `createBackendModule`, core services, extension points | Use `createBackend()` then `backend.add(import(...))` |

The new backend system features a plugin, module, and service architecture. Backend plugins provide core capabilities; backend modules extend plugins through extension points. A module must run in the same backend instance as the plugin it extends.

### Compatibility Matrix

| App frontend | App backend | Evaluated plugin | How to handle |
| --- | --- | --- | --- |
| Legacy | Legacy | Legacy plugin on both sides | Integrate following the plugin's README |
| New | New | Plugin supports both new systems | Install frontend feature and backend plugin/module per current docs |
| New | New | Legacy frontend, new backend | Use frontend conversion utility if appropriate; install backend directly |
| New | New | New frontend, legacy backend | Use `legacyPlugin` bridge if backend is not migrated yet; plan conversion |
| Legacy | New | Legacy frontend, new backend | Install frontend via legacy routes; install backend directly if new backend is supported |
| New | Legacy | New frontend, legacy backend | Install new frontend feature; use `legacyPlugin` bridge for backend if needed |

This matrix outlines what to check; it does not assert that every combination is supported by a given plugin. Final outcomes depend on each plugin's packages, exports, dependencies, and instructions.

## 3. Checking Which Frontend System a Plugin Supports

### Checking How the Plugin Is Declared

In a legacy frontend plugin, you typically see:

```ts
import { createPlugin, createRoutableExtension } from '@backstage/core-plugin-api';

export const releasePlugin = createPlugin({
  id: 'release',
  routes: {
    root: rootRouteRef,
  },
});

export const ReleasePage = releasePlugin.provide(
  createRoutableExtension({
    name: 'ReleasePage',
    component: () => import('./components/ReleasePage').then(m => m.ReleasePage),
    mountPoint: rootRouteRef,
  }),
);
```

In the new frontend system, plugins are created with `createFrontendPlugin` and provide extensions:

```tsx
import { createFrontendPlugin } from '@backstage/frontend-plugin-api';
import { PageBlueprint } from '@backstage/frontend-plugin-api/alpha';

const releasePage = PageBlueprint.make({
  params: {
    path: '/releases',
    loader: () => import('./components/ReleasePage').then(m => <m.ReleasePage />),
  },
});

const releasePlugin = createFrontendPlugin({
  pluginId: 'release',
  extensions: [releasePage],
});

export default releasePlugin;
```

This example illustrates plugin organization; certain blueprints or exports may live under `/alpha` depending on the version. Verify actual export paths and release stages in the package.

### Checking Package Exports

Open the plugin's `package.json` and inspect:

- `exports["."]`: default entry point.
- `exports["./alpha"]`: alpha entry point if the plugin provides new frontend system or alpha APIs.
- `typesVersions`: type declaration mappings for subpath exports.
- `peerDependencies`: frontend APIs required by the plugin.

Example exports structure:

```json
{
  "name": "@acme/plugin-release",
  "exports": {
    ".": "./src/index.ts",
    "./alpha": "./src/alpha.tsx",
    "./package.json": "./package.json"
  }
}
```

Having `./alpha` only indicates the package exposes an alpha entry point. It does not prove that entry point supports the full new frontend system. Open the entry point file and confirm it exports `createFrontendPlugin` or a plugin instance following the new API.

### Checking the Community Plugins Support Table

The `backstage/community-plugins` repository maintains a compatibility table for the new frontend system. The table typically includes these columns:

| Column | Meaning |
| --- | --- |
| `package` | Package name |
| `role` | Frontend plugin or frontend plugin module |
| `supported` | Plugin has declared support for the new frontend system |
| `Tested with Backstage version` | Backstage version used during testing |
| `alpha` | New frontend system support is exported under `/alpha` |
| `readme` | Package installation documentation |

If the `supported` column is blank, do not assume the plugin is compatible. Read the plugin's README, package exports, and tests to determine its status. The table is auto-generated from the repository and may change over time; re-check at deployment time.

### Installing a Frontend Plugin for Testing

For a legacy frontend app, install the package into the app:

```bash
yarn --cwd packages/app add @backstage-community/plugin-release
```

Then import the page/plugin and declare the route per the plugin's README. Example:

```tsx
import { ReleasePage } from '@backstage-community/plugin-release';

<FlatRoutes>
  <Route path="/releases" element={<ReleasePage />} />
</FlatRoutes>
```

For a new frontend app, if the plugin has a feature export:

```bash
yarn --cwd packages/app add @backstage-community/plugin-release
```

An app configured with the following feature discovery setting and built with `@backstage/cli` can automatically discover the plugin from the app's dependencies:

```yaml
app:
  packages: all
```

If installing manually:

```tsx
import { createApp } from '@backstage/frontend-defaults';
import releasePlugin from '@backstage-community/plugin-release/alpha';

const app = createApp({
  features: [releasePlugin],
});

export default app.createRoot();
```

The `/alpha` path is only an example. Use the exact subpath published in the plugin's README and `package.json`. If a plugin does not yet support the new frontend system, `@backstage/core-compat-api` provides `convertLegacyPlugin` and legacy extension converters, such as `convertLegacyPageExtension` for converting pages. Converters require explicitly listing the extensions to convert; they do not automatically transform all legacy plugin behavior into new extensions. Use them as a bridge for third-party plugins during transition periods.

## 4. Checking Which Backend System a Plugin Supports

### New Backend System Plugins

New backend plugins are typically created using `createBackendPlugin`:

The new backend system is production-ready; many plugins and modules in the ecosystem have been converted. However, each package must still be checked individually because not every plugin has migrated.

```ts
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';
import { Router } from 'express';

export const releaseBackendPlugin = createBackendPlugin({
  pluginId: 'release',
  register(env) {
    env.registerInit({
      deps: {
        logger: coreServices.logger,
        http: coreServices.httpRouter,
      },
      async init({ logger, http }) {
        const router = Router();
        router.get('/health', (_req, res) => {
          logger.info('Release plugin health check');
          res.json({ status: 'ok' });
        });
        http.use(router);
      },
    });
  },
});

export default releaseBackendPlugin;
```

The backend app installs the plugin via:

```ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();
backend.add(import('@acme/plugin-release-backend'));
backend.start();
```

If a package default-exports a new-style plugin instance, the backend can load it via dynamic import as shown. A package that only provides `createRouter` or `PluginEnvironment` under the legacy contract is not sufficient evidence of new backend system support.

### Backend Modules Extending a Plugin

Backend modules add behavior to an existing plugin, such as adding a Catalog Entity Provider or Scaffolder action. Backend modules typically use `createBackendModule` and an extension point exported by the target plugin:

```ts
import {
  coreServices,
  createBackendModule,
} from '@backstage/backend-plugin-api';
import { catalogProcessingExtensionPoint } from '@backstage/plugin-catalog-node';
import { ReleaseCatalogProcessor } from './ReleaseCatalogProcessor';

export const releaseCatalogModule = createBackendModule({
  pluginId: 'catalog',
  moduleId: 'release-processor',
  register(env) {
    env.registerInit({
      deps: {
        catalog: catalogProcessingExtensionPoint,
        logger: coreServices.logger,
      },
      async init({ catalog, logger }) {
        catalog.addProcessor(new ReleaseCatalogProcessor(logger));
      },
    });
  },
});

export default releaseCatalogModule;
```

This module extends `catalog` via an extension point. It must be installed in the same backend instance as the Catalog backend. A module extends only one target plugin; it can depend on multiple extension points belonging to that plugin and on core services.

### Indicators of a Legacy Backend Plugin

Legacy plugins typically look like:

```ts
import type { PluginEnvironment } from '@backstage/backend-common';
import { Router } from 'express';

export default async function createPlugin(env: PluginEnvironment) {
  const router = Router();
  router.get('/health', (_req, res) => {
    env.logger.info('Release plugin health check');
    res.json({ status: 'ok' });
  });
  return router;
}
```

Actual function names and structures vary by plugin. Indicators to check include `PluginEnvironment`, `createRouter`, `routerOptions`, or manually constructed dependency wiring.

While migrating a backend app to the new system, `legacyPlugin` from `@backstage/backend-common` can serve as a bridge for old backend plugins:

```ts
import { createBackend } from '@backstage/backend-defaults';
import { legacyPlugin } from '@backstage/backend-common';

const backend = createBackend();

backend.add(
  legacyPlugin('release', import('./plugins/release')),
);

backend.start();
```

This is a compatibility wrapper allowing a new backend app to keep loading a legacy plugin. It does not mean the plugin has been converted to `createBackendPlugin` or fully supports new backend system extension points. For third-party plugins, check migration docs and support status before deciding between using a wrapper or upgrading the plugin.

### Checking Community Plugins Backend Compatibility

The Community Plugins repository has compatibility documentation covering Backstage releases and frontend/backend system status. When reading the tables, distinguish:

- Which Backstage version the workspace/package declares compatibility with.
- New backend system support status.
- New frontend system support status.
- Tested version.

A plugin having backend support does not mean its frontend package also supports the new frontend system. Check each package and role individually.

## 5. Checking Backstage Versions and Dependencies

Compatibility does not depend only on frontend/backend APIs. Plugins also depend on versions of core packages, Node.js, TypeScript, and external libraries.

### Backstage Releases and Package Versions Are Two Concepts

A Backstage release is a set of packages tested to work together. Each individual package still has its own SemVer version. Therefore:

- Do not compare a package version number directly with a Backstage release number.
- Check the app's release line and the plugin package version.
- Read the changelog for breaking changes, deprecations, and upgrade instructions.
- Do not assume `^1.x` of a package is compatible with every Backstage release.

Backstage has `main` and `next` release lines. `next` lets you preview upcoming changes but offers fewer guarantees around breaking changes. For production, choose a stable release and test plugins against that exact release.

### Version Skew Rules to Remember

According to the Backstage Release & Versioning Policy:

1. Packages within each App Core group must be on the same Backstage release.
2. App Core must be on the same or a newer release than Plugin Core and related dependencies.
3. Plugin Core and Library packages of the same plugin must be on the same Backstage release.
4. Matching frontend and backend plugins should be on the same release; when updating this pair, the backend must be deployed before or simultaneously with the frontend.
5. Plugin Core/Library may be older than App Core per the version skew policy; do not arbitrarily mix core packages from different releases.

### Reading `package.json`

Check the following fields:

| Field | What to verify |
| --- | --- |
| `name` | Correct frontend/backend/module package |
| `version` | Package release being installed |
| `peerDependencies` | Backstage API or React/MUI versions required by the plugin |
| `dependencies` | Runtime libraries pulled in by the plugin |
| `engines` | Node.js versions supported by the package, if declared |
| `exports` | Default entry point, `/alpha`, `/beta`, and subpaths |
| `backstage.role` | Package role if declared in metadata |

`peerDependencies` is an important constraint but not complete proof. A plugin may build cleanly yet still fail at runtime due to API changes, missing configuration, or an uninstalled backend route.

### Checking Community Plugins `backstage.json`

In Community Plugins, per-workspace compatibility tables are generated from the Backstage version field in the `backstage.json` file at the workspace root. This table is useful for seeing which Backstage release a workspace targets. However, read the specific package's README and tests because a workspace may contain multiple packages with different roles.

### Dependency Inspection Commands

Run from the root of the Backstage monorepo:

```bash
yarn why @backstage/core-plugin-api
yarn why @backstage/frontend-plugin-api
yarn why @backstage/backend-plugin-api
yarn why @backstage/backend-common
```

These commands show which packages bring an API into the dependency graph and why multiple versions exist. After installing a plugin, run:

```bash
yarn install --immutable
yarn tsc
yarn build
yarn test
```

Some repositories do not have a shared root `test` script; in that case, run tests according to the workspace/plugin README. Do not use successful dependency installation as the sole criterion for confirming compatibility.

## 6. Checking Compatibility with External Systems

Being able to run on the Backstage frontend/backend does not mean a plugin is compatible with every version of an external service. A Kubernetes plugin may require specific Kubernetes APIs; a Git provider plugin may require a specific GitHub Enterprise or GitLab version; a CI/CD plugin may need specific API endpoints and permissions.

Evaluate these factors separately:

| Item | Questions to answer |
| --- | --- |
| External product/version | Which product versions has the plugin been tested with? |
| API protocol | REST, GraphQL, webhooks, or specific API versions? |
| Authentication | OAuth app, PAT, service account, workload identity, or custom token? |
| Network | Can the backend reach the endpoint via DNS, proxy, TLS, and firewall? |
| Permissions | Which scopes/roles does the token need, and does it follow least privilege? |
| Rate limits | How does the plugin handle retries, pagination, and throttling? |
| Configuration | Are there a schema, examples, and a list of required environment variables? |
| Data model | Which fields or formats does the plugin assume from the external service? |

Credentials for external services should generally reside in the backend. Never put server-side tokens into frontend configuration or the JavaScript bundle. Verify API proxies, CORS, authorization, and user access permissions.

## 7. Pre-Installation Plugin Evaluation Process

Perform these steps in order:

1. **Define the need:** Does the plugin need a page, entity card, backend API, provider, action, or module?
2. **Locate the right packages:** Identify frontend, backend, module, and related library packages.
3. **Read the README:** Note install commands, configuration, routes, annotations, and mandatory dependencies.
4. **Check the frontend system:** Look for legacy APIs, `createFrontendPlugin`, `/alpha` entry points, and feature discovery status.
5. **Check the backend system:** Look for legacy router/`PluginEnvironment`, `createBackendPlugin`, `createBackendModule`, and extension points.
6. **Check releases:** Compare tested Backstage versions, peer dependencies, changelogs, and version skew.
7. **Check external targets:** Confirm API version, authentication, network, rate limits, and permissions.
8. **Install in a test environment:** Install packages into the proper workspace and configure with test secrets.
9. **Build and test:** Run type checking, build, unit tests, and integration tests per the README.
10. **Smoke test:** Open pages, verify routes, call backend APIs, check entity cards, and verify with users of different permission levels.
11. **Document results:** Record plugin version, Backstage release, frontend/backend support, external system, and known limitations.

### Compatibility Record Table

| Axis | Status to record | Evidence |
| --- | --- | --- |
| Legacy frontend | Yes / No / Unknown | README, legacy export, tests |
| New frontend | Yes / Alpha / Not available / Unknown | `/alpha`, feature export, compatibility table |
| Legacy backend | Yes / No / Unknown | `createRouter`, `PluginEnvironment`, tests |
| New backend | Yes / Bridge / Not available / Unknown | `createBackendPlugin`, module, `legacyPlugin` |
| Backstage release | Tested version | `backstage.json`, compatibility table, CI |
| External product | Tested version/API | README, changelog, integration tests |
| Node.js/TypeScript | Supported versions | `engines`, root app config, and CI |
| Security/configuration | Pass / Needs action | Config schema, token scopes, auth tests |

If evidence for an axis cannot be found, record `Unverified` and run tests. Do not change that status to `Yes` simply because the package is published on npm.

## 8. Hands-On Example: Evaluating a Full-Stack Plugin

Suppose the Platform team wants to install a `release-dashboard` plugin to display releases on entity pages and call an internal API.

### Step 1: Identify Packages

Suppose the publisher provides:

- `@acme/plugin-release-dashboard`: frontend.
- `@acme/plugin-release-dashboard-backend`: backend.
- `@acme/plugin-release-dashboard-common`: shared types.

Read the README to determine which packages need to be installed and required configurations. Do not install only the frontend if the page depends on backend endpoints that have not been deployed.

### Step 2: Check Frontend

If the package only exports a legacy `ReleaseDashboardCard`, check whether the app uses the legacy or new frontend. If the app uses the new frontend, look for an `/alpha` export or conversion guide. Verify the entity card appears in the right place and receives the proper entity context.

### Step 3: Check Backend

If the backend package default-exports a `createBackendPlugin` instance, it can be loaded directly into the new backend. If the README only provides a router factory, check whether a `legacyPlugin` bridge is compatible or if migration is required.

### Step 4: Check Versions

Cross-check `peerDependencies` of the frontend, backend, and common packages against the app release. Ensure frontend and backend packages share the same plugin release per the version skew policy. If the backend changes APIs, deploy the backend before or alongside the frontend.

### Step 5: Test Integration

- Configure the internal API URL in the backend.
- Inject tokens via a secret manager.
- Verify users without release permissions cannot view sensitive actions.
- Check timeouts, retries, and rate limits.
- Open the entity page, verify the card loads data properly, and confirm backend logs do not expose tokens.

### Step 6: Record Results

Example results after testing in staging:

| Item | Example result |
| --- | --- |
| Legacy frontend | Yes |
| New frontend | Yes, `/alpha` export |
| Legacy backend | Yes |
| New backend | Yes, plugin default-exported under new backend system |
| Backstage release | Record exact tested release |
| External API | Tested against staging API version |
| Security | Token on backend; permission tests passed |

This is only a report format example. Do not apply these illustrative results to a real plugin without running tests.

## 9. Troubleshooting

| Symptom | Common cause | How to check |
| --- | --- | --- |
| Package installs but plugin does not appear | Feature discovery disabled or wrong export path | Check `app.packages`, `@backstage/cli`, `exports`, and app startup logs |
| `/alpha` import not found | Plugin does not export that subpath or package version is too old | Check `package.json` and installed version |
| Legacy plugin fails to install into new frontend | No new frontend export yet | Use converter for third-party plugins or wait/upgrade package |
| New backend reports missing `createBackendPlugin` | Plugin only has legacy router | Check `legacyPlugin` bridge or newer backend plugin version |
| Module fails to load | Missing target plugin or wrong `pluginId` | Check `backend.add`, module target, and extension point |
| Module installs but extension does not run | Module depends on extension point not exported by plugin | Check exact node package and version |
| TypeScript reports peer dependency mismatch | Core API versions misaligned or package outdated | Run `yarn why`, inspect peerDependencies and version skew |
| Frontend runs but API returns 404 | Backend plugin not installed, wrong route, or wrong proxy | Check backend package, route, and app proxy config |
| API returns 401/403 | Wrong credentials, auth policy, or user permissions | Check token scope, identity, and backend authorization |
| Plugin fails calling external API | API version, TLS, proxy, DNS, or rate limit | Check backend logs, network, and provider API |
| Build succeeds but runtime fails | API change, missing config, or duplicate dependency | Check changelog, runtime logs, and integration tests |
| Frontend/backend run different releases | Version skew between the two packages | Compare releases and deploy backend before/with frontend |

## 10. Production Acceptance Checklist

- [ ] Correctly identified frontend, backend, module, and shared library packages.
- [ ] Documented legacy/new frontend system support.
- [ ] Documented legacy/new backend system support.
- [ ] Checked `package.json`, exports, and peerDependencies.
- [ ] Identified the Backstage release the plugin was tested against.
- [ ] Checked release skew across App Core, Plugin Core, and packages of the same plugin.
- [ ] Corresponding frontend and backend plugins are compatibly released.
- [ ] Identified external system API/version.
- [ ] Configuration, secrets, and permissions verified.
- [ ] Built and tested in a staging environment.
- [ ] Tested pages, routes, APIs, entity extensions, and error flows.
- [ ] Bridge/migration plan in place if one side is still legacy.
- [ ] Plugin owner, update plan, and changelog monitoring process assigned.

## 11. Lab Exercise

**Scenario:** The Platform team needs to select a CI/CD plugin from Community Plugins to display build status on Component pages. The Backstage app is currently migrating to the new frontend system and new backend system.

**Requirements:**

1. Find the plugin's frontend package, backend package, and related modules.
2. Inspect the README, `package.json`, peerDependencies, exports, and changelog.
3. Determine whether the plugin supports legacy frontend, new frontend, legacy backend, and new backend.
4. Find the Backstage version tested by the workspace/plugin.
5. Identify the required API version and credentials for the CI provider.
6. Install the plugin in staging; if a compatibility wrapper is needed, document the rationale and limitations.
7. Build frontend/backend and run tests per the README.
8. Open a Component page, verify build status renders, and confirm the backend calls the CI API.
9. Test with a user lacking project access to verify data is protected.
10. Record results in the compatibility table and propose conditions for promoting the plugin to production.

**Completion criteria:** Evidence documented for each frontend/backend axis; Backstage and external API versions identified; packages/dependencies build cleanly; UI and backend function in staging; access permissions and credentials verified; legacy/alpha limitations clearly recorded.

## 12. Self-Check Questions

1. Why must frontend compatibility and backend compatibility be evaluated independently?
2. What do the package suffixes `-backend`, `-react`, `-node`, and `-common` indicate?
3. How does `createFrontendPlugin` differ from legacy `createPlugin`?
4. What roles do `createBackendPlugin` and `createBackendModule` play?
5. Where must a backend module be installed relative to the plugin it extends?
6. Does an `/alpha` export prove an entire plugin is stable?
7. What problem does `convertLegacyPlugin` solve and what are its limitations?
8. How does the `legacyPlugin` bridge differ from migrating a plugin to the new backend system?
9. Why must you check both the Backstage release and peerDependencies together?
10. Why does the backend plugin of a full-stack pair need to be deployed before or alongside the frontend?

**Hints:** The two axes are independent; suffixes indicate package roles; new frontend uses plugin instances/extensions; new backend uses plugins/modules and extension points; modules share the same backend instance as the target plugin; `/alpha` only indicates the export's release stage; converters require specifying extensions; legacyPlugin is a bridge; release and peer dependencies determine version compatibility; frontend/backend of the same plugin must share the same release.

## References

- [Backstage – Architecture Overview](https://backstage.io/docs/overview/architecture-overview/) — app, frontend, backend, and plugin package structure.
- [Backstage – Release & Versioning Policy](https://backstage.io/docs/overview/versioning-policy/) — Backstage releases, package versioning, version skew, and release stages.
- [Backstage – Installing Frontend Plugins](https://backstage.io/docs/frontend-system/building-apps/installing-plugins/) — feature discovery, installing packages, and manual installation.
- [Backstage – Frontend Plugins](https://backstage.io/docs/frontend-system/architecture/plugins/) — `createFrontendPlugin`, plugin ID, extensions, and routes.
- [Backstage – Converting 3rd-party Plugins](https://backstage.io/docs/frontend-system/building-apps/plugin-conversion/) — compatibility utilities for legacy frontend plugins.
- [Backstage Community Plugins – New Frontend System Support](https://github.com/backstage/community-plugins/blob/main/docs/compatibility/new-frontend-system.md) — new frontend system support status, tested releases, and alpha entry points.
- [Backstage – Backend System](https://backstage.io/docs/backend-system/) — plugins, modules, services, and split backend deployment capabilities.
- [Backstage – Plugin Modules](https://backstage.io/docs/backend-system/architecture/modules/) — extension points and how modules extend plugins.
- [Backstage – Migrating your Backend](https://backstage.io/docs/backend-system/building-backends/migrating/) — migrating backend apps and using `legacyPlugin` during migration.
- [Backstage – Migrating Frontend Plugins](https://backstage.io/docs/frontend-system/building-plugins/migrating/) — migrating frontend plugins to the extension-based system.
- [Backstage Community Plugins – Compatibility](https://github.com/backstage/community-plugins/tree/main/docs/compatibility) — compatibility tables for Backstage releases and new frontend/backend systems.

Community plugin compatibility documentation changes with each release and repository state. Re-check the README, compatibility tables, package exports, and changelog for the exact plugin version before deployment. This lesson guides the evaluation process; final compatibility must be confirmed by building and running integration tests on your actual Backstage app.
