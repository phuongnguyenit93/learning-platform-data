# Distinguishing Package Installation, Backend Registration, and Frontend Wiring

## 1. Lesson Objectives

A Backstage plugin is typically distributed across one or more npm packages. However, adding a package to a workspace only places its source code into the application's dependency graph. For a plugin to actually work, you must place the right packages into the right runtimes, register the backend portion if the plugin handles server-side processing, and wire pages, cards, tabs, or navigation extensions into the frontend.

These three actions are related but do not replace one another:

1. **Install packages**: declare dependencies in the appropriate workspace—usually `packages/app` for frontend and `packages/backend` for backend.
2. **Register backend**: add the backend plugin or backend module to the backend instance so it initializes and serves APIs.
3. **Wire frontend**: bring the frontend plugin/extensions into the app, connect routes, and place content on the appropriate pages.

A plugin can be frontend-only, backend-only, or both. For instance, a simple Tech Radar page may only require a frontend; an API syncing external systems needs a backend; the Kubernetes plugin typically needs a frontend for rendering and a backend for querying clusters. Understanding package structure prevents situations where the UI renders but APIs are disabled, or the backend runs but users have no navigation path to open the feature.

This lesson is part of the **Plugin Ecosystem** chapter of the **DEVOPS_BACKSTAGE** module. The module builds a developer portal using the Software Catalog, ownership metadata, Software Templates, and TechDocs; plugins add connections to CI/CD, monitoring, cloud, testing, and DevOps tools for a self-service experience. After this lesson, you will be able to:

- Explain the roles of frontend, backend, common, and library packages.
- Determine whether a package belongs in the app or backend workspace.
- Distinguish installing a dependency from registering a runtime feature.
- Register backend plugins and backend modules in the New Backend System.
- Wire frontend plugins into the New Frontend System via feature discovery or manual imports.
- Integrate plugins into apps using the Legacy Frontend System.
- Connect routes between plugins and lay out pages, sidebars, and entity content.
- Configure plugins, credentials, authentication, and permissions per plugin documentation.
- Check compatibility, maintenance, security, and quality of third-party plugins.
- Test a plugin end-to-end from dependencies to APIs and UI after deployment.

## 2. Understanding Plugin Structure Before Installing

### 2.1. App, Backend, and Plugins

Backstage has three main parts:

- **Core** provides the foundational framework capabilities.
- **App** is the frontend portal configured and deployed by the organization.
- **Plugins** add features to the app, whether open-source or internal.

App and backend are the two entry points of a Backstage project. The app brings together frontend plugins and customizes user experience. The backend runs backend plugins, core services, and system integrations. A deployment can split out multiple backend services to isolate or scale specific functional groups.

```mermaid
flowchart TD
    U["Developer"] --> A["Backstage App"]
    A --> F["Frontend plugins / extensions"]
    F -->|"HTTP API"| B["Backstage backend"]
    B --> P["Backend plugins"]
    P --> I["External systems"]
    P --> D["Database / storage"]
    F --> C["Catalog entity pages"]
    F --> T["TechDocs / Search / Scaffolder"]
```

A frontend plugin does not automatically create server-side APIs. A backend plugin does not automatically create pages, sidebar items, or entity cards. The app must have the right UI pieces, the backend must have the right APIs, and both sides must share a compatible contract.

### 2.2. Common Package Types

A plugin can be split into multiple packages to reuse code and separate concerns:

| Package suffix | Role | Typically used in |
| --- | --- | --- |
| `plugin-<id>` | Main frontend plugin, pages, and extensions | `packages/app` |
| `plugin-<id>-backend` | Main backend plugin, APIs, and server logic | `packages/backend` |
| `plugin-<id>-react` | Shared React components, hooks, or utilities | Other frontend plugins |
| `plugin-<id>-node` | Shared Node.js/backend utilities | Other backend plugins |
| `plugin-<id>-common` | Types, models, clients, or cross-environment utilities | Frontend/backend |
| `plugin-<id>-backend-module-<name>` | Module extending a backend plugin via an extension point | `packages/backend` |
| `plugin-<id>-module-<name>` | Frontend module or extension depending on plugin architecture | `packages/app` |

Package naming is a common convention, not a guarantee that every plugin publishes all of these package types. Some plugins are frontend-only, backend-only, or structured across multiple packages as needed. Always read the README and package metadata for the exact plugin version.

### 2.3. How Do Plugins and Modules Differ?

A **plugin** provides a foundational capability with its own ID. For example, the Catalog backend provides entity management APIs. A **module** adds behavior to an existing plugin through an extension point exposed by that plugin.

For example, the Catalog backend can be extended by a module providing a processor or entity provider. A module is not a standalone backend plugin capable of replacing the Catalog; it depends on the target plugin's extension point. In the New Backend System, the module must be registered in the backend so the extension point is configured before the target plugin initializes.

When reading installation instructions, note whether documentation refers to a package as:

- A frontend plugin.
- A backend plugin.
- A backend module.
- A frontend extension or frontend module.
- A library package providing only APIs, types, or components.

Installing a library package does not mean you have installed a plugin with pages or APIs.

## 3. Step One: Installing Packages in the Right Workspace

### 3.1. Frontend Packages

Frontend packages are added as dependencies of the app:

```bash
yarn --cwd packages/app add @backstage-community/plugin-tech-radar
```

Do not add frontend plugins to `packages/backend` just because you want the backend to know about them. The app is what compiles and bundles the UI. When the package is installed, the package manager updates dependencies and the lockfile; the next step depends on which frontend system your app uses.

### 3.2. Backend Packages

Backend packages are added to the backend workspace:

```bash
yarn --cwd packages/backend add @backstage/plugin-kubernetes-backend
```

This command downloads dependencies and updates the lockfile. With the New Backend System, the package still needs to be registered using `backend.add(...)` in the backend entry point. With some legacy backend plugins, installing the package must be paired with legacy router initialization and route mounting.

### 3.3. Shared Packages

Other plugins depend on `-react`, `-node`, or `-common` packages. These packages are typically dependencies of other plugins and do not create standalone pages or APIs.

Do not manually install every package sharing a prefix unless documentation instructs you to. Use the documented entry-point packages and let the package manager resolve indirect dependencies to avoid duplicate library versions.

### 3.4. Installed Dependencies Do Not Mean Features Are Active

You can think of state across layers:

| Action | What is in place | What is not guaranteed yet |
| --- | --- | --- |
| Install frontend package | Frontend code is in the dependency graph | Page is enabled (if app doesn't use feature discovery); routes and extensions are configured |
| Install backend package | Backend code is in the dependency graph | Plugin is initialized and APIs are mounted |
| Register backend plugin | Backend feature is initialized | Frontend has a page or card to display it |
| Wire frontend page | Users can open the page | Backend APIs, credentials, and data are ready |
| Configure plugin | Runtime receives config values | Credentials have correct permissions or external system is reachable |

Therefore, verify the corresponding signal after each step: workspace dependency, plugin registration in the backend, routes/extensions in the app, and live connectivity to external systems.

## 4. Step Two: Registering Backend Plugins

### 4.1. New Backend System

The New Backend System is recommended for modern Backstage deployments. It creates a backend instance with `createBackend`, then adds plugins/modules to run via `backend.add`.

Example registering the Kubernetes backend:

```ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-kubernetes-backend'));

backend.start();
```

`backend.add(import(...))` lets the backend load features from packages. Calling `backend.start()` starts the backend once required features are declared.

For custom-built plugins, the package usually default-exports the plugin instance, allowing similar dynamic import registration. Plugin IDs must be unique within a backend.

### 4.2. Registering Backend Modules

If a plugin requires an extension module, install the module package separately and register both the target plugin and the module:

```ts
const backend = createBackend();

backend.add(import('@backstage/plugin-catalog-backend'));
backend.add(
  import('@backstage/plugin-catalog-backend-module-example'),
);

backend.start();
```

The module name in this example is illustrative; substitute the actual package provided by the plugin. Modules typically extend an extension point on the target plugin, such as adding an entity provider, processor, or route integration.

Installing a module while forgetting `backend.add` can leave the extension uninitialized. Registering a module without the target plugin or with an incompatible extension point version can cause backend startup failures.

### 4.3. Configuring Backend Plugins

Backend plugins typically read configuration from `app-config.yaml` under a namespace tied to the plugin ID. Illustrative example:

```yaml
example:
  baseUrl: https://service.internal.example
  requestTimeout:
    seconds: 10
```

Key names and data types must match the plugin's schema/documentation. Never invent field names expecting the plugin to recognize them. If the plugin needs tokens, passwords, or private keys, reference secrets via environment variables/secret managers and grant least-privilege permissions.

After registering and configuring, restart or redeploy the backend according to organizational procedures. Inspect startup logs to verify the plugin initialized, routes registered, and credentials are accessible.

### 4.4. Verifying Backend Plugin APIs

A backend plugin usually exposes APIs under its own namespace, such as `/api/<plugin-id>`. Check the health endpoint or an endpoint documented in the README:

```bash
curl http://localhost:7007/api/example/health
```

The path and response above are illustrative; use the actual API of your plugin. Check:

- Is the endpoint mounted at the right prefix?
- Does the backend return authentication/authorization errors?
- Can the plugin connect to databases or external services?
- Do logs show configuration errors or dependency version mismatches?
- Does the API response match the contract expected by the frontend plugin?

If the package is installed but not registered in the backend, requests will usually not reach the plugin route. If the route exists but returns 401/403, inspect tokens, identity, permission policies, and service account privileges.

### 4.5. Legacy Backend

Some older plugins have not migrated to the New Backend System. Their docs may direct you to create routers with `createRouter` and mount them via the legacy backend's service builder. In this case:

1. Identify which backend system the plugin version supports.
2. Follow the exact entry point and lifecycle API published by the plugin.
3. Mount the router at the correct prefix.
4. Check router and middleware ordering.
5. Plan to migrate to the New Backend System once the plugin supports it.

Do not paste legacy `createRouter`/`addRouter` examples into a new backend. The two systems use different dependency injection, service, and feature registration mechanisms.

## 5. Step Three: Wiring UI with the New Frontend System

### 5.1. Feature Discovery

The New Frontend System supports auto-discovering frontend plugins from app dependencies. For new apps, `app.packages: all` is the default and recommended configuration:

```yaml
app:
  packages: all
```

When a frontend plugin is installed into `packages/app`, the Backstage CLI detects compatible features and adds them to the app. In most cases, manually importing plugins or adding routes by hand is unnecessary.

You can use `include` or `exclude` to limit discovered packages:

```yaml
app:
  packages:
    include:
      - '@backstage/plugin-catalog'
      - '@backstage/plugin-search'
```

Or exclude packages:

```yaml
app:
  packages:
    exclude:
      - '@backstage/plugin-example'
```

Feature discovery requires building the app with `@backstage/cli`, which is the default Backstage app setup. When using `include`/`exclude`, verify the package is permitted if an installed plugin fails to appear.

### 5.2. Manually Importing Plugins

When you need to control ordering, configuration, or if feature discovery is disabled, import the plugin into `features` of `createApp`:

```ts
import { createApp } from '@backstage/frontend-defaults';
import techRadarPlugin from '@backstage-community/plugin-tech-radar/alpha';

const app = createApp({
  features: [techRadarPlugin],
});

export default app.createRoot();
```

The imported plugin must be a valid frontend feature export compatible with the frontend system in use. Never import backend packages into `features`.

### 5.3. Automatic Pages and Navigation

In the New Frontend System, plugins providing page extensions can automatically register routes and navigation items. The sidebar is generated by default from page extensions; manually adding a `SidebarItem` is usually unnecessary.

You can configure extensions via `app.extensions` in `app-config.yaml`, such as overriding a page path:

```yaml
app:
  extensions:
    - page:tech-radar:
        config:
          path: /engineering/radar
```

Extension IDs and config keys depend on the actual plugin. Read the plugin's extension docs before configuring. To reorder, group, or add navigation items, customize `app/nav` extensions following the New Frontend System rather than editing a legacy `Sidebar` component.

### 5.4. Route References and Linking Between Plugins

Plugins should not hard-code internal URLs of other plugins. The New Frontend System uses route references to link across plugins without knowing concrete paths.

- `routes` are routes a plugin exposes for other plugins to link to.
- `externalRoutes` are routes a plugin wants to link to, bound by the app to target routes.
- App integrators can configure specific paths for route references.

When wiring multiple plugins, check which external routes the README requires binding. Without bindings, the main page may open, yet internal links such as "View in Catalog" or "Open TechDocs" may fail to work.

### 5.5. Extensions on Entity Pages

Some plugins do not provide standalone pages; instead, they add cards, tabs, or content to Catalog entity pages. For example, the Kubernetes plugin displays cluster details for annotated Components; API Docs renders API definitions; TechDocs attaches documentation to entities.

In the New Frontend System, these parts are typically delivered as extensions that can be discovered and configured individually. Distinguish among:

- Standalone plugin pages.
- Entity content or entity cards.
- Search result items.
- Homepage widgets.
- Sidebar/navigation extensions.
- Shared frontend APIs or hooks.

Installing a package does not mean all of its extensions are enabled. Review the extension list and configuration instructions in the plugin docs.

## 6. Wiring UI with the Legacy Frontend System

### 6.1. When Is the Legacy Approach Used?

Older Backstage apps may still use `createApp`, `FlatRoutes`, `Route`, `EntityPage`, and `Root.tsx`. In this model, installing a frontend package does not automatically wire routes. Developers must import components and place them into the app structure.

Example adding a Tech Radar page:

```tsx
import { FlatRoutes, Route } from '@backstage/core-app-api';
import { TechRadarPage } from '@backstage-community/plugin-tech-radar';

const routes = (
  <FlatRoutes>
    <Route
      path="/tech-radar"
      element={<TechRadarPage width={1500} height={800} />}
    />
  </FlatRoutes>
);
```

This is a Tech Radar example following Legacy Frontend System instructions. Exact imports and components must match the plugin version in use.

### 6.2. Adding a Sidebar Item

In legacy apps, the sidebar is typically defined in `packages/app/src/components/Root/Root.tsx`. After adding a route, add a navigation item so users can find the page:

```tsx
import RadarIcon from '@material-ui/icons/Assessment';
import { SidebarItem } from '@backstage/core-components';

// Inside Sidebar
<SidebarItem
  icon={RadarIcon}
  to="tech-radar"
  text="Tech Radar"
/>
```

`to` points to the corresponding route in the app. If you add a `SidebarItem` without creating the route, users can click the nav item but cannot open the page.

### 6.3. Adding Plugins to `EntityPage`

For plugins providing cards or tabs on Catalog entities, legacy apps typically edit `packages/app/src/components/catalog/EntityPage.tsx`:

```tsx
import { EntityLayout } from '@backstage/plugin-catalog';

const entityPage = (
  <EntityLayout>
    <EntityLayout.Route path="/" title="Overview">
      <EntityOverviewContent />
    </EntityLayout.Route>
    <EntityLayout.Route path="/operations" title="Operations">
      <EntityOperationsContent />
    </EntityLayout.Route>
  </EntityLayout>
);
```

Component names in this example are placeholders. Substitute the actual content extensions exported by your plugin. Ensure routes only appear for relevant entities using predicates or entity switches required by the plugin.

### 6.4. Do Not Mix the Two UI Wiring Approaches

| Task | New Frontend System | Legacy Frontend System |
| --- | --- | --- |
| Install frontend package | Dependency in `packages/app` | Dependency in `packages/app` |
| Add plugin to app | Feature discovery or `features` | Import component/extension into app |
| Routes | Page extensions and route references | `FlatRoutes` and `Route` |
| Sidebar | Auto-generated navigation extension, overridable via `app/nav` | `SidebarItem` in `Root.tsx` |
| Entity page | Entity extensions | Wire content in `EntityPage.tsx` |
| UI configuration | `app.extensions` and plugin config | Props, app config, and app code |

Confirm your frontend system before following any tutorial. Outdated guides still appear online; using the wrong example can cause import errors or duplicate configurations.

## 7. Full Frontend and Backend Wiring

### 7.1. Requirements Matrix by Plugin Type

| Plugin type | Install package | Register backend | Wire frontend |
| --- | --- | --- | --- |
| Frontend-only | `packages/app` | No | Page/extension per frontend system |
| Backend-only | `packages/backend` | Yes | No UI; other consumers call the API |
| Full-stack | Corresponding app and backend packages | Yes | Page/card/extension |
| Backend module | `packages/backend` | Yes, alongside target plugin | Typically no dedicated UI |
| Frontend library | Dependency of app/other plugins | No | Components/hooks used by other plugins |
| Common library | Dependency of consuming packages | Not registered directly | Does not create UI directly |

Not every plugin requires all three steps. Frontend-only plugins only need installation and UI wiring. Backend-only plugins need installation and backend registration. Full-stack plugins require both sides plus API contract verification.

### 7.2. Kubernetes Integration Example

Kubernetes is an example of a plugin requiring both frontend and backend:

1. Install the frontend package into the app.
2. Install the backend package into the backend.
3. Register the Kubernetes backend in the New Backend System.
4. Configure cluster suppliers, credentials, and API access per the Kubernetes plugin docs.
5. Enable Kubernetes entity content in the app per your frontend system.
6. Add Kubernetes ID annotations to the corresponding Catalog entities.
7. Open a Component page to verify cluster data renders.

Installing only the frontend package allows the UI to compile, but backend APIs remain unavailable. Installing only the backend package makes APIs work, but users have no entity content to view the data.

### 7.3. Configuring Plugins and External Connections

Plugins may require additional settings:

- Base URL or endpoint of the external system.
- Integration tokens or OAuth providers.
- Lists of permitted clusters/projects/tenants.
- Entity annotations or labels to link data.
- Permission policies and role mappings.
- Timeouts, retries, pagination, or caching.
- Dedicated databases or storage.

These configurations cannot be inferred automatically from installing a package. Follow schemas and examples for your exact plugin release, store secrets in a secret manager/environment, and limit permissions on the backend identity.

### 7.4. Verifying the Frontend–Backend Contract

When the frontend calls the backend, check:

- API base path and route prefix.
- Auth tokens are sent properly.
- Backend authenticates the user or service identity appropriately.
- Response shape matches the frontend version.
- CORS/proxy and environment URLs are correct.
- Permission policies allow the operation.
- Errors display clearly instead of rendering a blank page.

Do not treat a page rendering cleanly as proof that a plugin is fully integrated. Walk through a realistic business flow, such as opening an entity, inspecting data, performing an action, or loading resources.

## 8. Vetting Third-Party Plugins Before Adding to the Portal

### 8.1. Checking Provenance and Maintenance

Before installing a plugin, check:

- Is the plugin in the Backstage Plugin Directory or Community Plugins repository?
- Does the repository have recent releases, responsive issue/PR handling, and clear maintainers?
- Does the package support your app's Backstage version and frontend/backend systems?
- Are there README docs, config schemas, migration notes, and production guidance?
- Are there tests, type definitions, and a build pipeline?
- Does the license comply with organizational policy?
- Does the dependency tree contain outdated or vulnerable packages?

Community plugins still require evaluation as third-party dependencies. Listing in a directory does not replace security reviews or compatibility testing.

### 8.2. Checking Packages and Compatibility

Inspect the plugin's `package.json`:

- `peerDependencies` indicate expected Backstage/core versions.
- `dependencies` list runtime packages that will be installed.
- `exports` show supported entry points, such as `/alpha`.
- `backstage.role` or related metadata can help identify the package type.
- Accompanying frontend/backend packages share synchronized versions and releases.

Never force-install a different core package version just to silence a peer dependency warning. Check release notes and version matrices before overriding. `/alpha` exports are experimental APIs; be prepared for changes and track migrations.

### 8.3. Security and Privileges

Plugins can execute code inside the browser or the backend process. Before granting access, evaluate:

- Which systems does the backend plugin need to read/write?
- Are credentials scoped more broadly than needed?
- Does the frontend plugin send sensitive data to external endpoints?
- Do APIs enforce authentication and authorization?
- Does the plugin log tokens or sensitive payloads?
- Are there endpoints enabling destructive or production-modifying operations?
- Does configuration allow untrusted users to control URLs or queries?

Never place secrets in public frontend config. Credentials for external systems must stay in the backend or secret manager unless plugin documentation explicitly specifies public client configuration.

### 8.4. Controlling Versions and Dependency Drift

Use your repository's package manager and lockfile to control versions. When upgrading:

1. Read release notes for the plugin and Backstage.
2. Check breaking changes and migrations.
3. Update sibling packages together if the plugin requires synchronized versions.
4. Run appropriate type checks, lints, and tests.
5. Build frontend and backend.
6. Smoke test routes, APIs, and entity extensions.
7. Deploy through canary/staging before production if your process supports it.

Avoid mixing plugins released for widely divergent Backstage releases without verifying compatibility. Older plugins may import deprecated APIs or depend on the legacy frontend system.

## 9. Repeatable Plugin Integration Workflow

### 9.1. Pre-Start Checklist

| Item | What to determine |
| --- | --- |
| Goal | Which capability do users need? |
| Plugin packages | Frontend, backend, full-stack, or module? |
| Compatibility | Which Backstage versions and systems are supported? |
| Dependencies | Which packages need to be installed, and in which workspaces? |
| Registration | Which backend plugins/modules must be added? |
| UI integration | Page, sidebar, entity card, tab, or search result? |
| Configuration | Which keys are mandatory? |
| Security | Credentials, permissions, endpoints, and data scope? |
| Verification | How will APIs, routes, UI, and data be tested? |
| Operations | Logs, metrics, timeouts, retries, and upgrade owner? |

### 9.2. Implementation Sequence

```mermaid
flowchart TD
    A["Select plugin and read docs"] --> B["Check compatibility / security"]
    B --> C["Install packages in right workspace"]
    C --> D{"Has backend package?"}
    D -->|"Yes"| E["Register plugin/module"]
    D -->|"No"| F["Skip backend registration"]
    E --> G["Configure credentials and service"]
    F --> H["Wire frontend if UI exists"]
    G --> H
    H --> I["Build and test API / route / entity"]
    I --> J{"Checks pass?"}
    J -->|"Not yet"| K["Fix config or version"]
    K --> I
    J -->|"Pass"| L["Deploy and monitor"]
```

### 9.3. Post-Integration Smoke Tests

A minimal smoke test suite:

- Backend starts cleanly with no module resolution errors.
- Logs confirm the backend plugin/module initialized.
- API endpoints respond properly with auth enforced.
- Frontend builds cleanly with no import/export errors.
- Routes render or extensions appear on the intended pages.
- Sidebars or nav links route to the correct paths.
- Entity annotations/metadata are read correctly if the plugin depends on the Catalog.
- Authorized users can view and execute actions per their roles.
- External system errors are displayed gracefully.
- No credentials or sensitive data appear in browser bundles or logs.

## 10. Troubleshooting

| Symptom | Common cause | Resolution direction |
| --- | --- | --- |
| Package installs cleanly but page does not appear | Feature discovery disabled, package excluded, or app uses legacy system | Check `app.packages`, feature imports, or legacy route config |
| Backend API returns 404 | Package not registered or wrong route prefix | Check `backend.add`, plugin ID, and API path |
| Page opens but shows no data | Backend not installed, API error, or entity missing annotations | Check backend plugin, network, and Catalog metadata |
| Module not found during build | Package installed in wrong workspace or export path missing | Check dependencies and version-appropriate entry points |
| Peer dependency warning | Plugin/core versions incompatible | Check `peerDependencies` and release notes |
| Sidebar lacks plugin entry | Plugin has no page extension or app is legacy | Check extensions or add `SidebarItem` in legacy apps |
| Link between two plugins fails | External route unbound or route path hard-coded | Check route references and app route config |
| Entity card does not render | Entity extension missing or filter doesn't match entity | Check extension ID, predicate, and annotations |
| API returns 401 | Token missing, expired, or auth provider unconfigured | Check identity and token flow |
| API returns 403 | User/service identity lacks permission | Check permission policy and upstream permissions |
| Backend crashes at startup | Plugin/module version mismatch or invalid config schema | Read init logs; check dependencies and config schema |
| Frontend runtime error | Incompatible component/export or missing extension dependency | Check package release, browser console, and feature registration |
| Plugin works locally but fails in production | Differing environment variables, network, CORS, or secrets | Compare effective runtime config and real endpoints |
| Plugin upgrade breaks app route | Breaking change, route ref, or extension ID changed | Read migration guide and update app bindings |

## 11. Lab Exercise: Integrating a Full-Stack Plugin into the Developer Portal

### Scenario

The Platform Engineering team wants to surface Kubernetes information on Component pages so developers can view workloads and cluster status. The app currently uses the New Backend System and New Frontend System. The Catalog already contains service entities but has no Kubernetes integration yet.

### Steps

1. Read the Kubernetes plugin documentation and identify the frontend package, backend package, cluster config, and required annotations.
2. Check the Backstage version, peer dependencies, and plugin release notes.
3. Install the frontend package in `packages/app`.
4. Install the backend package in `packages/backend`.
5. Add the backend plugin in `packages/backend/src/index.ts` via `backend.add(import(...))`.
6. Configure the cluster supplier, API endpoints, credentials, and access permissions per the plugin docs.
7. Enable the frontend feature/extension per the New Frontend System.
8. Update a test entity in the Catalog with appropriate Kubernetes ID annotations.
9. Start the backend and frontend; inspect startup logs.
10. Test backend APIs and verify requests carry authentication.
11. Open the Component page, confirm Kubernetes content renders, and verify data comes from the right cluster.
12. Test with an unauthorized user to verify authorization.
13. Test when the cluster is unreachable to inspect the error state.
14. Document package versions, config keys, required permissions, and upgrade procedures.

### Completion Criteria

- Correctly identified frontend and backend packages.
- Dependencies installed into the right workspaces.
- Backend plugin registered and initialized cleanly.
- Frontend extension discovered and wired onto the proper page.
- Catalog entity linked to the cluster via valid metadata.
- APIs work with proper authentication and authorization.
- Unauthorized users cannot view out-of-scope data.
- Smoke tests cover startup, APIs, UI, and external system failures.
- Configuration docs and plugin upgrade procedures exist.

### Self-Check Questions

1. Why does installing a package not mean the plugin is working?
2. Which workspace is a frontend package typically installed into?
3. Which workspace is a backend package typically installed into?
4. What role does `backend.add(import(...))` perform?
5. How does a backend module differ from a backend plugin?
6. How does feature discovery work in the New Frontend System?
7. When do you need to manually import a plugin into `features`?
8. Why does the Legacy Frontend System require wiring routes and sidebars in code?
9. How do route references reduce coupling between plugins?
10. Why might a page open cleanly yet display no data?
11. What must be checked before promoting a community plugin to production?
12. Why must secrets never be placed in frontend configuration?

## 12. Plugin Integration Principles

- Read documentation and identify exact package types before installing.
- Install frontend packages in the app workspace and backend packages in the backend workspace.
- Distinguish dependency installation from runtime registration.
- Register backend plugins/modules using the mechanism matching your backend system.
- Use New Frontend System feature discovery when appropriate.
- Wire routes, sidebars, and entity content according to the proper frontend system; never mix legacy and new system examples.
- Check route references and extension bindings when plugins link to other plugins.
- Configure endpoints, credentials, permissions, and entity metadata per plugin docs.
- Vet provenance, maintenance, compatibility, dependencies, and security before adopting community plugins.
- Test backend, frontend, and real data flows after installation.
- Pin versions, read migration notes, and test before upgrading production.
- Monitor logs, API errors, frontend runtime, and external system health post-deployment.

## References

- [Backstage — Architecture Overview](https://backstage.io/docs/overview/architecture-overview/): relationships among core, app, frontend, backend, and plugins.
- [Backstage — Installing Plugins](https://backstage.io/docs/frontend-system/building-apps/installing-plugins/): installing frontend packages, feature discovery, include/exclude, and manual installation.
- [Backstage — Configuring App with Plugins](https://backstage.io/docs/getting-started/configure-app-with-plugins/): workflow for installing frontend plugins in the New Frontend System.
- [Backstage — Configuring App with Plugins (Old Frontend System)](https://backstage.io/docs/next/getting-started/configure-app-with-plugins--old/): routes and sidebar in legacy apps.
- [Backstage — Backend System: Building Plugins and Modules](https://backstage.io/docs/backend-system/building-plugins-and-modules/index/): creating backend plugins and modules.
- [Backstage — New Backend System](https://backstage.io/docs/plugins/new-backend-system/): registering backend features and migration status.
- [Backstage — Frontend Plugins](https://backstage.io/docs/frontend-system/architecture/plugins/): plugins, extensions, routes, and external routes.
- [Backstage — Frontend Routes](https://backstage.io/docs/next/frontend-system/architecture/routes/): route references and cross-plugin navigation.
- [Backstage — Migrating Apps](https://backstage.io/docs/frontend-system/building-apps/migrating/): migrating from the Legacy Frontend System to the New Frontend System.
