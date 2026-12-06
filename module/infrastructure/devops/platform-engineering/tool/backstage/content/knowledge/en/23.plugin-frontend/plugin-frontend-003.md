# Using Frontend Plugins, Modules, and Extensions for Your Active System

## 1. Lesson Objectives

Backstage has two generations of frontend systems in active real-world use: the Legacy Frontend System and the New Frontend System. Both allow integrating plugins into a Developer Portal, but they differ in how plugins are declared, pages are created, content is attached to the Software Catalog, APIs are managed, and navigation works.

In the Legacy Frontend System, apps typically assemble plugins manually using React components, routes, sidebars, and entity pages. In the New Frontend System, plugins provide extensions; the app composes them into an extension tree. A frontend module lets you add or replace extensions of an already-installed plugin without rewriting the entire plugin. Extension blueprints provide strongly typed templates for creating pages, APIs, entity cards, entity content, search result items, and many other parts.

This lesson belongs to the **Frontend Plugins** chapter of the **DEVOPS_BACKSTAGE** module. The module builds a developer portal with the Software Catalog, ownership metadata, Software Templates, and TechDocs; frontend plugins create an integrated experience across DevOps tools. After this lesson, you will be able to:

- Identify the Legacy Frontend System and New Frontend System in a Backstage app.
- Distinguish between frontend plugins, frontend modules, extensions, and extension blueprints.
- Install plugins using the mechanism matching your active system.
- Create a page extension using `PageBlueprint`.
- Add an entity card or entity content to the Software Catalog.
- Use a frontend module to add or override extensions of another plugin.
- Connect plugins via route references and external route bindings.
- Integrate Utility APIs, entity data, feature flags, and visibility conditions.
- Customize frontend plugins in the Legacy Frontend System via routes, sidebar, and `EntityPage`.
- Test components, extensions, routes, and integration behavior.
- Migrate an app from the Legacy to the New Frontend System in phases.

## 2. Identifying the App's Frontend System

### 2.1. Legacy Frontend System

A legacy app is typically initialized using `createApp` from `@backstage/app-defaults`. The list of plugins, API factories, routes, and UI components is explicitly wired in app code.

Common indicators:

- `packages/app/src/App.tsx` contains `createApp`, `FlatRoutes`, and `Route` components.
- Plugin pages are imported directly and placed inside routes.
- The sidebar is defined in `packages/app/src/components/Root/Root.tsx`.
- Entity pages are composed with `EntityLayout`, `EntityLayout.Route`, and `EntitySwitch`.
- Frontend APIs are declared via API factories and API references using the legacy pattern.

Example structure:

```tsx
import { createApp } from '@backstage/app-defaults';
import { FlatRoutes, Route } from '@backstage/core-app-api';
import { CatalogIndexPage } from '@backstage/plugin-catalog';

const routes = (
  <FlatRoutes>
    <Route path="/catalog" element={<CatalogIndexPage />} />
  </FlatRoutes>
);

const app = createApp({
  // Declare APIs, themes, sign-in page, and bindRoutes if needed.
});

const AppProvider = app.getProvider();
const AppRouter = app.getRouter();
const Root = app.getRoot();

const App = () => (
  <AppProvider>
    <AppRouter>
      <Root>{routes}</Root>
    </AppRouter>
  </AppProvider>
);

export default App;
```

This is a simplified example for recognizing legacy structure; real apps typically also configure APIs, themes, sign-in pages, entity pages, and root components. When integrating a plugin, inspect how your current app sets up routes and root components before copying instructions.

### 2.2. New Frontend System

The New Frontend System uses an extension tree to compose the UI. The app is typically created using `createApp` from `@backstage/frontend-defaults` and receives a list of `features`. A feature can be a frontend plugin or a frontend module.

Common indicators:

- `packages/app/src/App.tsx` imports `createApp` from `@backstage/frontend-defaults`.
- The app declares `features` or enables feature discovery.
- Plugins export a frontend plugin instance as their default export.
- Pages, navigation, APIs, and entity content are provided as extensions.
- App configuration can enable/disable or customize extensions via `app.extensions`.

Minimal app example:

```tsx
import { createApp } from '@backstage/frontend-defaults';
import catalogPlugin from '@backstage/plugin-catalog/alpha';

const app = createApp({
  features: [catalogPlugin],
});

export default app.createRoot();
```

In new apps, feature discovery is often enabled via:

```yaml
app:
  packages: all
```

Compatible frontend features are then discovered from the app package's dependencies. You can use `include` or `exclude` to control which packages are discovered. Feature discovery requires the app to be built with `@backstage/cli`. Check package exports and frontend system support if a plugin was installed but its features do not show up.

### 2.3. Quick Comparison

| Indicator | Legacy Frontend System | New Frontend System |
| --- | --- | --- |
| App initialization | `@backstage/app-defaults` | `@backstage/frontend-defaults` |
| Plugin registration | `plugins` or manual component/API imports | `features` and feature discovery |
| Plugin API | `createPlugin` | `createFrontendPlugin` |
| Page | `createRoutableExtension` and `Route` | `PageBlueprint` |
| Navigation | `FlatRoutes`, `RouteRef`, `SidebarItem` | Page/navigation extension and route reference |
| Entity page | `EntityLayout.Route`, `EntitySwitch` | `EntityCardBlueprint`, `EntityContentBlueprint` |
| Plugin customization | Props, API factories, and app code | Frontend modules, extension overrides, and `app.extensions` |
| Frontend module | No equivalent `createFrontendModule` API | `createFrontendModule` |

An app may be in a transitional phase and contain both legacy code and the New Frontend System. Accurately identify which system the plugin/page being integrated belongs to; do not pick an implementation approach solely based on the Backstage version.

## 3. Distinguishing Plugins, Modules, Extensions, and Blueprints

### 3.1. Frontend Plugin

A frontend plugin packages a group of capabilities for the app, such as:

- A standalone page like Tech Radar or Search.
- Subpages and tabs.
- Frontend APIs or Utility API factories.
- Entity cards/content for the Software Catalog.
- Search result renderers.
- Navigation items, page header actions, or themes.

In the New Frontend System, plugins are created with `createFrontendPlugin` from `@backstage/frontend-plugin-api`. Each plugin has a unique `pluginId` in the app. A plugin package usually exports a single plugin instance as its default export, either at the package root or at the `/alpha` subpath depending on support status.

### 3.2. Frontend Extension

An extension is a UI building block in the New Frontend System. An extension has:

- **ID**: a unique identifier within the app, formed from kind, namespace, and name.
- **Inputs**: data the extension receives from child extensions.
- **Outputs**: data the extension provides to its parent extension.
- **Attachment point**: the parent extension and input to which the extension attaches.
- **Factory**: a function that produces outputs when the app initializes the extension tree.
- **Configuration and conditions**: settings and enable/disable conditions if supported by the extension.

For example, a page extension produces a page; an entity content extension supplies content to an entity page; a navigation item extension attaches to an app navigation input. Extensions are assembled by the app into a tree, which the framework initializes and renders.

```mermaid
flowchart TD
    A["Backstage App"] --> B["App extension tree"]
    B --> C["Plugin: Catalog"]
    B --> D["Plugin: Search"]
    B --> E["Plugin: TechDocs"]
    C --> C1["Catalog page extension"]
    C --> C2["Entity content extension"]
    C --> C3["Entity card extension"]
    D --> D1["Search page extension"]
    D --> D2["Search result item extension"]
    E --> E1["TechDocs page extension"]
```

An extension is not a standalone React component. React components may be used inside the extension factory or loader; the extension adds the contract and attachment point so the app can place that component in the right spot.

### 3.3. Extension Blueprint

A blueprint is a template for creating an extension for a specific purpose. Instead of using the low-level `createExtension` API in most cases, plugin authors typically use built-in blueprints:

| Blueprint | Purpose | Typically provided by package |
| --- | --- | --- |
| `PageBlueprint` | Create a page bound to an app route | `@backstage/frontend-plugin-api` |
| `SubPageBlueprint` | Create a tab/subpage inside a page | `@backstage/frontend-plugin-api` |
| `ApiBlueprint` | Register or override a Utility API factory | `@backstage/frontend-plugin-api` |
| `EntityCardBlueprint` | Add a card to the Catalog entity page | `@backstage/plugin-catalog-react/alpha` |
| `EntityContentBlueprint` | Add a tab/content to the Catalog entity page | `@backstage/plugin-catalog-react/alpha` |
| `SearchResultListItemBlueprint` | Render a type of Search result | `@backstage/plugin-search-react/alpha` |
| `ThemeBlueprint` | Provide a theme | `@backstage/plugin-app-react/alpha` |
| `NavContentBlueprint` | Replace the entire navigation content | `@backstage/plugin-app-react/alpha` |
| `AppRootWrapperBlueprint` | Wrap the app root with a provider/component | `@backstage/plugin-app-react/alpha` |

Each blueprint has a `make` method accepting parameters tailored to its purpose. For example, `PageBlueprint.make` accepts `path`, `title`, `icon`, a route reference, and a `loader`. `EntityContentBlueprint.make` accepts `path`, `title`, and a `loader` for entity content.

### 3.4. Frontend Module

A frontend module is used to add to or override extensions of an existing plugin. Modules are created with `createFrontendModule` and must declare the `pluginId` of the target plugin.

A module is appropriate when an organization wants to:

- Add an entity tab to Catalog without modifying the Catalog package.
- Replace the Search page with a custom interface.
- Add or replace a plugin's navigation extension.
- Package internal customizations into a separate package with independent ownership and versioning.

If the target plugin is not installed in the app, the module is ignored and has no effect. When a module provides an extension with the same ID as an extension in the plugin, the module's extension takes precedence. Therefore, understand extension IDs and plugin IDs before creating a module.

**Frontend modules differ from backend modules.** Backend modules extend backend plugins via backend extension points; frontend modules attach or replace extensions in the app UI. Do not use packages or APIs of one system in place of the other.

## 4. Creating a Page Plugin in the New Frontend System

### 4.1. Creating the Plugin Package

You can scaffold the package using:

```bash
yarn new
```

Select a frontend plugin template matching your Backstage version. Some scaffolds may generate Legacy Frontend System code; in that case, convert the plugin wiring to the New Frontend System according to current documentation.

Illustrative package layout:

```text
plugins/service-health/
├── package.json
└── src/
    ├── components/
    │   └── ServiceHealthPage/
    │       └── index.tsx
    ├── routes.ts
    ├── plugin.tsx
    └── index.ts
```

### 4.2. Declaring the Route Reference

Route references allow other plugins to link to the page without depending on a specific path:

```ts
import { createRouteRef } from '@backstage/frontend-plugin-api';

export const rootRouteRef = createRouteRef();
```

Separating route references into their own file avoids circular imports between the plugin definition and components.

### 4.3. Creating the Page Extension

The page is created with `PageBlueprint`. Its loader uses dynamic import so the component is only fetched when the page needs to be rendered:

```tsx
import {
  createFrontendPlugin,
  PageBlueprint,
} from '@backstage/frontend-plugin-api';
import { rootRouteRef } from './routes';

export const serviceHealthPage = PageBlueprint.make({
  params: {
    routeRef: rootRouteRef,
    path: '/service-health',
    title: 'Service health',
    loader: () =>
      import('./components/ServiceHealthPage').then(
        m => <m.ServiceHealthPage />,
      ),
  },
});

const serviceHealthPlugin = createFrontendPlugin({
  pluginId: 'service-health',
  title: 'Service health',
  extensions: [serviceHealthPage],
  routes: {
    root: rootRouteRef,
  },
});

export default serviceHealthPlugin;
```

The page extension provides the route, title, and loader. With proper configuration, the plugin's title/icon is used as the default for navigation. A page can be a simple screen or a sub-application with multiple tabs.

### 4.4. Installing the Page Plugin into the App

Add the package as a dependency of the app:

```bash
yarn --cwd packages/app add @internal/plugin-service-health
```

If the app has feature discovery enabled with `app.packages: all`, the plugin may be discovered automatically. If you need control over ordering or feature discovery is not enabled, import the plugin into `features`:

```tsx
import { createApp } from '@backstage/frontend-defaults';
import serviceHealthPlugin from '@internal/plugin-service-health';

const app = createApp({
  features: [serviceHealthPlugin],
});

export default app.createRoot();
```

Do not add backend plugins to `features`. The frontend app's `features` list accepts frontend plugins, frontend modules, and compatible frontend features.

## 5. Adding an Entity Card or Tab to the Software Catalog

### 5.1. Choosing Card or Content

Use `EntityCardBlueprint` when content is brief and can be viewed immediately on the overview page, such as the latest build status or alert count. Use `EntityContentBlueprint` when a dedicated tab with richer information is needed, such as deployment history, quality reports, or runtime operations.

| Need | Suitable blueprint |
| --- | --- |
| A few KPIs or summary status | `EntityCardBlueprint` |
| Deployment table or detailed logs | `EntityContentBlueprint` |
| Content specific to one entity kind | Blueprint combined with suitable predicate/filter |
| Information viewed across multiple tabs | Entity content and group config |

### 5.2. Creating an Entity Content Extension

Example plugin adding a Health tab to the entity page:

```tsx
import { createFrontendPlugin } from '@backstage/frontend-plugin-api';
import { EntityContentBlueprint } from '@backstage/plugin-catalog-react/alpha';

const healthContent = EntityContentBlueprint.make({
  name: 'health',
  params: {
    path: '/health',
    title: 'Health',
    group: 'overview',
    filter: 'kind:component',
    loader: () =>
      import('./components/EntityHealth').then(
        m => <m.EntityHealth />,
      ),
  },
});

// Combine with serviceHealthPage created earlier in the same plugin package.
const serviceHealthPlugin = createFrontendPlugin({
  pluginId: 'service-health',
  extensions: [serviceHealthPage, healthContent],
});

export default serviceHealthPlugin;
```

Entity content is rendered inside the entity page; it is not a standalone page and must not create a second router adapter. The component can read the current entity via Catalog hooks such as `useEntity` from `@backstage/plugin-catalog-react`.

If you need tab grouping, icons, or visibility conditions, consult the blueprint parameters and entity page configuration for your exact version. Never add a separate router inside entity content when the parent page already manages routing.

### 5.3. Creating an Entity Card Extension

An entity card can be used to display a build summary:

```tsx
import { createFrontendPlugin } from '@backstage/frontend-plugin-api';
import { EntityCardBlueprint } from '@backstage/plugin-catalog-react/alpha';

const buildStatusCard = EntityCardBlueprint.make({
  name: 'build-status',
  params: {
    filter: 'kind:component',
    type: 'peek',
    loader: () =>
      import('./components/BuildStatusCard').then(
        m => <m.BuildStatusCard />,
      ),
  },
});

export default createFrontendPlugin({
  pluginId: 'build-status',
  extensions: [buildStatusCard],
});
```

Exact parameter names should be verified against the API reference of your installed Catalog React version. Card components must handle loading, empty, error, and permission states on their own; never assume every entity has CI/CD data.

### 5.4. Retrieving Entity Data

An entity content component can read the current entity:

```tsx
import { useEntity } from '@backstage/plugin-catalog-react';

export function EntityHealth() {
  const { entity } = useEntity();

  const owner = entity.spec?.owner ?? 'unknown';
  const name = entity.metadata.name;

  return (
    <section>
      <h2>{name}</h2>
      <p>Owner: {owner}</p>
    </section>
  );
}
```

Catalog metadata helps the component identify the service and correlate with external data sources. Prefer entity references or well-defined annotations rather than inferring URLs or IDs from display names.

## 6. Using Frontend Modules to Extend or Replace Plugins

### 6.1. Creating a Module Attached to a Target Plugin

Suppose an organization wants to add an Operations tab to Catalog using an internal package:

```tsx
import { createFrontendModule } from '@backstage/frontend-plugin-api';
import { EntityContentBlueprint } from '@backstage/plugin-catalog-react/alpha';

const operationsContent = EntityContentBlueprint.make({
  name: 'operations',
  params: {
    path: '/operations',
    title: 'Operations',
    group: 'deployment',
    filter: 'kind:component',
    loader: () =>
      import('./components/OperationsContent').then(
        m => <m.OperationsContent />,
      ),
  },
});

const catalogOperationsModule = createFrontendModule({
  pluginId: 'catalog',
  extensions: [operationsContent],
});

export default catalogOperationsModule;
```

The module takes effect only when the Catalog plugin is installed. Install the module package into the app and add it to `features`:

```tsx
import { createApp } from '@backstage/frontend-defaults';
import catalogPlugin from '@backstage/plugin-catalog/alpha';
import catalogOperationsModule from '@internal/catalog-operations';

const app = createApp({
  features: [catalogPlugin, catalogOperationsModule],
});

export default app.createRoot();
```

If Catalog is already auto-discovered, there is no need to add the plugin a second time. Ensure the module is installed and discovered/registered by the app as a frontend feature.

### 6.2. Overriding an Existing Extension

When you need to change a page or component provided by a plugin, use extension overrides or `plugin.withOverrides`. Conceptual example:

```tsx
import searchPlugin from '@backstage/plugin-search';

const customizedSearchPlugin = searchPlugin.withOverrides({
  extensions: [
    searchPlugin.getExtension('page:search').override({
      params: {
        loader: () =>
          import('./CustomSearchPage').then(
            m => <m.CustomSearchPage />,
          ),
      },
    }),
  ],
});

export default customizedSearchPlugin;
```

The extension ID in this example must be verified against your actual plugin version and app. Use overrides when you want to alter a specific extension. If you only need to change `title`, `path`, `icon`, or a supported option, prefer configuring the extension via app config before replacing the whole implementation.

### 6.3. Rules for Overrides

- Overriding an extension creates a new instance; it does not mutate the original extension.
- An extension with a matching ID can replace an existing extension.
- If replacing output declarations, it must satisfy the contract required by the parent extension.
- When overriding a factory, you can invoke the original factory to preserve existing behavior.
- Do not override an entire large page just to change one result renderer or a small tab.
- Verify the target plugin is installed in the app.
- Test precedence when multiple modules or overrides affect the same extension.

A frontend module can apply a shared condition via `if`, for example enabling a group of extensions only when a feature flag or condition matches. Conditions on plugins/modules combine with extension conditions per framework rules.

## 7. Connecting Plugins via Route References

### 7.1. Why Not Hard-Code URLs?

Standalone plugins should not assume another plugin's page always lives at a specific URL. App integrators can change paths, hide pages, or swap implementations. Route references create an indirection layer so plugins build links without knowing final URLs.

The New Frontend System has three kinds of route references:

- **Route reference**: identifies a route provided by the plugin itself.
- **Sub-route reference**: a child route relative to a parent route.
- **External route reference**: a route in another plugin that this plugin wants to link to.

### 7.2. Declaring Routes Provided by a Plugin

A plugin declares a route reference and exports it via its `routes` property:

```ts
import {
  createRouteRef,
  createFrontendPlugin,
  PageBlueprint,
} from '@backstage/frontend-plugin-api';

const rootRouteRef = createRouteRef();

const page = PageBlueprint.make({
  params: {
    routeRef: rootRouteRef,
    path: '/service-health',
    title: 'Service health',
    loader: () =>
      import('./components/ServiceHealthPage').then(
        m => <m.ServiceHealthPage />,
      ),
  },
});

export default createFrontendPlugin({
  pluginId: 'service-health',
  extensions: [page],
  routes: {
    root: rootRouteRef,
  },
});
```

Other plugins can link to this route via an external route reference bound by the app.

In a plugin definition, `routes` are target routes the plugin exposes for others to link to; `externalRoutes` are outgoing routes the plugin wants to link to in other plugins. For example, Catalog can expose an index route and declare an external route to open Scaffolder's component creation page:

```tsx
import {
  createExternalRouteRef,
  createFrontendPlugin,
} from '@backstage/frontend-plugin-api';

const createComponentExternalRouteRef = createExternalRouteRef();

const catalogPlugin = createFrontendPlugin({
  pluginId: 'catalog',
  extensions: [catalogPage],
  routes: {
    index: catalogIndexRouteRef,
  },
  externalRoutes: {
    createComponent: createComponentExternalRouteRef,
  },
});
```

The plugin merely publishes the reference; the app integrator decides which actual route it binds to. This prevents Catalog from directly importing Scaffolder.

### 7.3. Binding External Routes in the App

Suppose Catalog links to the Scaffolder component creation page. The app can bind the route in config:

```yaml
app:
  routes:
    bindings:
      catalog.createComponent: scaffolder.createComponent
      scaffolder.componentDetails: catalog.details
```

Route reference names must match the routes actually exported by the plugins. An external route can be bound in code via the app's bind routes option or through config. If a binding does not exist and has no default target, links may fail to generate or not work.

### 7.4. Using Route References in Components

A plugin uses the route reference hook to obtain the path:

```tsx
import { useRouteRef } from '@backstage/frontend-plugin-api';
import { rootRouteRef } from '../routes';

export function OpenServiceHealthLink() {
  const getServiceHealthPath = useRouteRef(rootRouteRef);

  if (!getServiceHealthPath) {
    return null;
  }

  return <a href={getServiceHealthPath()}>Open service health</a>;
}
```

Do not render a link if the external route is unbound or the target route does not exist. In that case, the UI should hide the action or display an appropriate state rather than rendering a broken link.

### 7.5. Routing Inside a Page

In the current New Frontend System, the app manages browser history and each page can choose an appropriate router adapter. Existing pages maintain compatibility with React Router v6 matching; when migrating a page to React Router v7 or TanStack Router, place the adapter inside the lazy-loaded page component. Entity content is already inside the entity page's adapter, so do not add a second adapter to tabs or cards.

## 8. Using APIs, Configuration, and Feature Flags in a Frontend Plugin

### 8.1. Using Utility APIs Instead of Coupling Logic into Components

Frontend plugins often need identity, catalog, discovery, fetch, or custom APIs. Backstage Utility APIs provide shared contracts and factory implementations registered in the app. Plugins can call APIs via corresponding hooks rather than creating singletons or passing credentials from components.

In the New Frontend System, API factories can be supplied via `ApiBlueprint`. Components retrieve APIs using `useApi` and the API reference defined/exported by the plugin. General example:

The plugin's `api.ts` file needs to declare the API interface, API reference, and implementation; the plugin registers the implementation with `ApiBlueprint`. The snippet below only illustrates how a page consumes the API.

```tsx
import { useApi } from '@backstage/frontend-plugin-api';
import { serviceHealthApiRef } from '../api';

export function ServiceHealthPage() {
  const healthApi = useApi(serviceHealthApiRef);

  // Use the API to load service status and render loading/error/data.
  return <div>Service health view</div>;
}
```

API implementations must handle timeouts, network errors, and invalid data. If an API calls an external system with dedicated credentials, route it through a backend API with authorization instead of embedding secrets in the frontend.

### 8.2. Extension Configuration

Extensions can declare a config schema so app integrators can alter behavior. For example, a page may allow customizing its title or display mode. Configuration is placed under `app.extensions` with the corresponding extension ID.

General configuration example:

```yaml
app:
  extensions:
    - page:service-health:
        config:
          path: /platform/service-health
```

Exact config structure depends on the extension blueprint and plugin. Not every React component prop automatically becomes configurable from YAML; the plugin author must declare the schema and consume it.

### 8.3. Feature Flags and Visibility Conditions

Plugins can declare feature flags on the plugin definition and consume the corresponding Utility API. The New Frontend System also supports an `if` condition on plugins, modules, or extensions to control feature installation/initialization.

Use conditions to:

- Hide an unrolled-out feature.
- Enable a page for test users or staging environments.
- Show an extension only when the plugin has relevant data.
- Vary configuration per environment.

Hiding UI does not replace authorization. The backend must still authenticate and authorize every sensitive operation or data access. Users can call APIs directly even if the button is absent.

## 9. Integrating Plugins in the Legacy Frontend System

### 9.1. Creating a Plugin and Routable Extension

In the legacy system, plugins are created with `createPlugin` from `@backstage/core-plugin-api`. Pages are wrapped as routable extensions with `createRoutableExtension`:

```tsx
import {
  createPlugin,
  createRoutableExtension,
  createRouteRef,
} from '@backstage/core-plugin-api';

const rootRouteRef = createRouteRef({
  id: 'service-health',
});

export const serviceHealthPlugin = createPlugin({
  id: 'service-health',
  routes: {
    root: rootRouteRef,
  },
});

export const ServiceHealthPage = serviceHealthPlugin.provide(
  createRoutableExtension({
    name: 'ServiceHealthPage',
    component: () =>
      import('./components/ServiceHealthPage').then(
        m => m.ServiceHealthPage,
      ),
    mountPoint: rootRouteRef,
  }),
);
```

Routable extensions are typically lazy-loaded and tied to a route reference. The route reference can also be used to construct links from other components or plugins.

### 9.2. Mounting Routes in the App

In `packages/app/src/App.tsx`, import the page and place it inside `FlatRoutes`:

```tsx
import { FlatRoutes, Route } from '@backstage/core-app-api';
import { ServiceHealthPage } from '@internal/plugin-service-health';

const routes = (
  <FlatRoutes>
    <Route
      path="/service-health"
      element={<ServiceHealthPage />}
    />
  </FlatRoutes>
);
```

The route path is where the app mounts the page. If the plugin's route reference is exported under plugin `routes`, the app and other plugins can use that route reference to link instead of hard-coding URL strings.

### 9.3. Adding Navigation to the Sidebar

In a legacy app, add a navigation item in the Root component:

```tsx
import { SidebarItem } from '@backstage/core-components';
import HealthAndSafetyIcon from '@material-ui/icons/HealthAndSafety';

// Inside Sidebar
<SidebarItem
  icon={HealthAndSafetyIcon}
  to="service-health"
  text="Service health"
/>
```

`to` must point to a mounted route. A `SidebarItem` does not create a route on its own. If the route does not exist, users will hit an error page when clicking the navigation item.

### 9.4. Adding Content to EntityPage

A plugin can export components for embedding into the legacy entity page. Apps commonly edit `packages/app/src/components/catalog/EntityPage.tsx`:

```tsx
import { EntityLayout } from '@backstage/plugin-catalog';
import { EntityHealthContent } from '@internal/plugin-service-health';

const entityPage = (
  <EntityLayout>
    <EntityLayout.Route path="/" title="Overview">
      <EntityOverviewContent />
    </EntityLayout.Route>
    <EntityLayout.Route path="/health" title="Health">
      <EntityHealthContent />
    </EntityLayout.Route>
  </EntityLayout>
);
```

In real apps, `entityPage` is typically placed inside `EntitySwitch` to select content based on entity `kind` or `type`. For example, the Health tab should only appear for Components with matching annotations or metadata. Use `EntitySwitch.Case` or custom predicates to avoid rendering content for the wrong entity types.

### 9.5. Legacy Frontend APIs

Legacy plugins usually declare APIs with `createApiRef`, and the app supplies implementations via API factories such as `createApiFactory`. Components use the `useApi` hook from the legacy API package.

When a plugin needs a Catalog entity, it can use hooks like `useEntity` from `@backstage/plugin-catalog-react`. Verify API refs and packages for your exact version; do not copy a Legacy Frontend System Utility API factory directly into the New Frontend System without converting its contract.

## 10. Choosing an Implementation Approach for Your Active System

| Requirement | New Frontend System | Legacy Frontend System |
| --- | --- | --- |
| Create plugin | `createFrontendPlugin` | `createPlugin` |
| Package page | `PageBlueprint` | `createRoutableExtension` |
| Add page to app | Feature discovery or `features` | `FlatRoutes` and `Route` |
| Add entity tab | `EntityContentBlueprint` | `EntityLayout.Route` |
| Add entity card | `EntityCardBlueprint` | React component embedded in `EntityPage` |
| Add customization module | `createFrontendModule` | No equivalent API |
| Override plugin | `plugin.withOverrides` or frontend module | Replace props, routes, or components in app |
| Navigation | Page/navigation extension | `SidebarItem` in Root |
| Link plugins | Route reference and external route binding | `RouteRef` and `bindRoutes` |
| Frontend API | Utility API and `ApiBlueprint` | API ref and API factory |
| Config customization | `app.extensions` and extension config schema | App config, props, and app code |

Do not port instructions from one system to the other merely by renaming imports. You must adapt the composition model, routing, APIs, and entity content as well.

## 11. Migrating Gradually from Legacy to the New Frontend System

### 11.1. Two-Phase Migration

Backstage documentation recommends migrating apps in two phases:

1. **Hybrid configuration**: make minimal changes so the app runs on the New Frontend System alongside compatibility helpers and remaining legacy parts.
2. **Complete transition**: gradually migrate plugins, routes, entity content, and APIs; once the replacements are verified stable, delete the corresponding legacy code.

Hybrid mode reduces the scope of change in a single deployment, but it should not be maintained indefinitely. Compatibility helpers and legacy support may be removed in future versions.

### 11.2. Checking Whether a Plugin Supports the New Frontend System

Before migrating a plugin:

- Check if the plugin has a New Frontend System default export or an `/alpha` subpath.
- Check if the package provides `createFrontendPlugin`, extension blueprints, and route refs.
- Identify the pages, entity content, APIs, and external routes currently used by the app.
- Read the plugin's migration guide and release notes.
- For third-party plugins lacking support, check conversion utilities in `@backstage/core-compat-api`.

Feature discovery only installs compatible features the app can detect from package exports. A plugin with only legacy exports may need compatibility wrappers or retain legacy integration during the transition.

### 11.3. Removing Legacy Routes After Replacement

After the new page is installed and verified:

1. Open the app via the new route and verify behavior.
2. Verify external route bindings still point to the intended targets.
3. Ensure no other plugin still uses the old route ref.
4. Remove the legacy route and old component imports.
5. For the Catalog entity page, replace each tab/card with its corresponding extension.
6. Remove compatibility helpers once no remaining feature needs them.
7. Run app-wide smoke tests after each batch of changes.

Do not delete legacy routes simply because the new plugin is installed. If a legacy route still takes precedence or is referenced elsewhere, the app may still render the old page or encounter broken links.

## 12. Testing Frontend Plugins and Extensions

### 12.1. Testing Standalone Components

Use `renderInTestApp` from `@backstage/frontend-test-utils` to render components inside a Backstage test app environment. Components should be tested independently of extensions when they can be reused in multiple places.

Check:

- Rendered output with valid data.
- Loading, empty, and error states.
- Entity data missing optional fields.
- API timeouts or error responses.
- Users with and without permissions.
- Responsive layout and keyboard navigation.

### 12.2. Testing Extensions

`createExtensionTester` lets you instantiate an extension in a harness and render its output. You can add additional extensions to verify inputs/outputs, pass config, and mock APIs.

Example:

```tsx
import { screen } from '@testing-library/react';
import {
  createExtensionTester,
  renderInTestApp,
} from '@backstage/frontend-test-utils';
import { serviceHealthPage } from './plugin';

describe('Service health page extension', () => {
  it('renders the page', async () => {
    const tester = createExtensionTester(serviceHealthPage);

    await renderInTestApp(tester.reactElement());

    expect(
      await screen.findByText('Service health'),
    ).toBeInTheDocument();
  });
});
```

This is an illustrative example; in a real package, keep extension exports internal for testing while the package entry point exports only the plugin instance per convention.

### 12.3. Testing App Integration

Smoke tests should confirm:

- Feature discovery or manual feature registration picks up the plugin.
- Pages appear at the right path and in navigation.
- External route bindings produce valid links.
- Entity cards/content appear only for matching entities.
- Utility APIs have working implementations and accurate responses.
- Feature flags/config apply properly.
- There are no runtime errors or duplicate extension ID errors.
- Production build succeeds.

### 12.4. Testing Migrations

While running in hybrid mode, verify both paths:

- Users on legacy pages can continue operating during the transition.
- Users testing the New Frontend System see the new extensions.
- Route bindings do not point to deleted routes.
- Entity content is not rendered twice.
- After legacy routes are removed, the new pages retain proper navigation and access control.

## 13. Troubleshooting

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| Plugin installed but does not appear | Feature discovery disabled, package excluded, or incompatible exports | Check `app.packages`, package exports, and `features` |
| Duplicate Plugin ID | Two plugin instances share the same `pluginId` | Change ID or remove duplicate plugin |
| Frontend module has no effect | Target plugin not installed or module unregistered | Check `pluginId`, dependencies, and feature list |
| Extension does not render | Extension not attached to an input or incompatible output | Check attachment point, inputs, and outputs |
| Page missing navigation item | Missing title/icon or page extension not discovered | Check `PageBlueprint` params and feature registration |
| Route reference returns `undefined` | External route unbound or target route not installed | Check `app.routes.bindings` and plugin `routes` |
| Entity tab does not appear | Missing entity extension, mismatched filter, or Catalog page unsupported | Check blueprint, entity kind, and plugin version |
| Entity content routing errors | Unnecessary router adapter added inside entity content | Use the entity page's adapter; avoid improperly nested routers |
| Override does not replace page | Different extension ID or module targets wrong plugin ID | Check extension ID, namespace, and `pluginId` |
| Legacy page still appears | Legacy route still registered with higher precedence | Verify NFS page then remove legacy route |
| Error importing `/alpha` | Plugin version lacks alpha export or wrong package installed | Check package exports and matching release |
| UI works but API fails | Backend/API implementation unavailable or auth misconfigured | Check API ref, backend, proxy, and permissions |
| Feature flag has no effect | Flag undeclared or incorrect predicate | Check plugin `featureFlags` and extension `if` |
| App fails after migration | Conflicting compatibility helpers or legacy routes | Check each migration phase and migration guide |

## 14. Practice Lab: Adding a Service Health Page and Catalog Tab

### Scenario

The Platform Engineering team wants to provide a Service Health page so developers can view an overview of service health. Each Component in the Catalog also needs a Health tab displaying its own status. The app currently has one New Frontend System environment and one legacy app used to compare the transition process.

### Steps

1. Determine whether the app uses the Legacy or New Frontend System via entry points and route structure.
2. Create the `service-health` frontend plugin package.
3. Create a route reference and page extension with `PageBlueprint`.
4. Declare the plugin with `createFrontendPlugin` and export it as default.
5. Install the plugin into the app; verify feature discovery or add it to `features`.
6. Create an `EntityContentBlueprint` for the Health tab.
7. Read the current entity using `useEntity`; resolve the service key via agreed-upon metadata/annotations.
8. Create a frontend API to fetch health status via the backend API.
9. Add a frontend module if the Health tab needs to be packaged separately to extend Catalog.
10. Bind an external route if another plugin needs to link to Service Health.
11. Configure `title`, `path`, `icon`, and `group` for the extension.
12. Write component and extension tests using `renderInTestApp`/`createExtensionTester`.
13. Verify loading, empty, error, and permission states.
14. On the legacy app, integrate the page using `createRoutableExtension`, `FlatRoutes`, and `SidebarItem`.
15. Add the tab to `EntityPage.tsx` using `EntityLayout.Route`.
16. Compare code organization, routing, and extension design between the two systems.
17. If migrating, keep the app in hybrid mode during testing and only remove legacy routes after verifying the new pages.

### Completion Criteria

- Accurately identified each app's frontend system.
- Service Health page is installed and renders on the correct route.
- Health entity tab appears only for matching entities.
- Component retrieves entity metadata properly via Catalog APIs/hooks.
- External route bindings work.
- Frontend module only takes effect when the target plugin is installed.
- API includes loading/error handling and contains no secrets in the frontend.
- Component, extension, and app integration tests pass.
- Legacy app has proper routes/sidebar/entity content.
- Migration notes exist to remove legacy code once transition is complete.

### Self-Check Questions

1. Which indicators distinguish the Legacy Frontend System from the New Frontend System?
2. How does a frontend plugin differ from a frontend module?
3. What components make up an extension and how are they assembled into the app?
4. Why should extension blueprints be used instead of `createExtension` in most cases?
5. What two purposes do `PageBlueprint` and `EntityContentBlueprint` serve?
6. What effect does a frontend module have if its target plugin is not installed?
7. When should you use an extension override vs. simple app config?
8. How do route references reduce plugin coupling to concrete URLs?
9. Where should external routes be bound?
10. Why should entity content not introduce a second router adapter?
11. When should compatibility wrappers be kept for legacy plugins?
12. Why must new pages be verified before removing legacy routes?
13. Which parts does `createExtensionTester` help test?
14. Why does hiding a button in the frontend not replace backend authorization?

## 15. Principles for Using Frontend Plugins, Modules, and Extensions

- Identify the active frontend system before following a tutorial.
- Install frontend plugins as app dependencies and verify appropriate package exports.
- Use `createFrontendPlugin` for new plugins in the New Frontend System.
- Use `createFrontendModule` to add or override extensions of a target plugin.
- Use `PageBlueprint`, `EntityCardBlueprint`, `EntityContentBlueprint`, and suitable blueprints over low-level APIs whenever possible.
- Keep extension IDs unique and attachment points compatible with inputs/outputs.
- Use route references and external route bindings instead of hard-coding URLs across plugins.
- Use Utility APIs to share API contracts and avoid embedding credentials in the frontend.
- In the Legacy Frontend System, wire pages, sidebars, and entity content according to the existing route/component tree.
- Do not mix legacy and New Frontend System APIs without a compatibility layer.
- Test components, extensions, routes, APIs, and permission states.
- Migrate the app in phases; delete legacy code only after new extensions are working and verified.

## References

- [Backstage — Frontend Plugins](https://backstage.io/docs/frontend-system/architecture/plugins/): plugin instances, plugin IDs, extensions, routes, and external routes.
- [Backstage — Installing Plugins](https://backstage.io/docs/frontend-system/building-apps/installing-plugins/): plugin installation and feature discovery.
- [Backstage — Building Frontend Plugins](https://backstage.io/docs/frontend-system/building-plugins/): `createFrontendPlugin`, `PageBlueprint`, APIs, and entity content.
- [Backstage — Frontend Extensions](https://backstage.io/docs/frontend-system/architecture/extensions/): extension IDs, inputs, outputs, and attachment points.
- [Backstage — Extension Blueprints](https://backstage.io/docs/frontend-system/architecture/extension-blueprints/): creating extensions with blueprints.
- [Backstage — Common Extension Blueprints](https://backstage.io/docs/frontend-system/building-plugins/common-extension-blueprints/): Page, EntityCard, EntityContent, Search result, navigation, and API blueprints.
- [Backstage — Frontend Modules API](https://backstage.io/api/stable/functions/_backstage_frontend-plugin-api.index.createFrontendModule.html): creating modules and targeting plugins.
- [Backstage — Extension Overrides](https://backstage.io/docs/frontend-system/architecture/extension-overrides/): overriding extensions and `plugin.withOverrides`.
- [Backstage — Frontend Routes](https://backstage.io/docs/frontend-system/architecture/routes/): route references, sub-routes, and external route bindings.
- [Backstage — Testing Frontend Plugins](https://backstage.io/docs/frontend-system/building-plugins/testing/): `renderInTestApp`, `createExtensionTester`, and API mocks.
- [Backstage — Migrating Apps](https://backstage.io/docs/frontend-system/building-apps/migrating/): transitioning apps via hybrid mode and completing migration.
- [Backstage — Legacy Plugin Development](https://backstage.io/docs/plugins/plugin-development/): `createPlugin`, `createRoutableExtension`, and `RouteRef` in the Legacy Frontend System.
