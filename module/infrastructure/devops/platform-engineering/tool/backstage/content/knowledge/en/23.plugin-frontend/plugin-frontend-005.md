# Defining Routes and Linking Routes Between Plugins

> **Chapter: Frontend Plugins.** In **DEVOPS_BACKSTAGE**, Software Catalog entity pages can link to pages provided by other plugins. If each plugin builds URLs using raw path strings, changing routes or reorganizing the portal can break links in many places. Backstage uses route references to decouple link generation from concrete paths: plugins publish navigation targets, while the app decides which route each reference binds to. This lesson explains how to define routes, declare parameters, create subroutes, link Catalog with Scaffolder, and test navigation in both the old frontend system and the new frontend system.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish URL/path, route, route reference, and route binding.
2. Identify which plugin owns a route and which app is responsible for mounting routes.
3. Create regular `RouteRef`, `SubRouteRef`, and `ExternalRouteRef`.
4. Declare routes with path parameters and build parameterized links.
5. Use `useRouteRef` to generate URLs and `useRouteRefParams` to read parameters.
6. Publish plugin routes via `routes` and declare outgoing targets via `externalRoutes`.
7. Bind routes between two plugins using `bindRoutes` or app configuration.
8. Design default targets and optional external routes.
9. Define routes for the old frontend system using `createRoutableExtension`.
10. Define page routes in the new frontend system using `PageBlueprint`.
11. Distinguish app routing from nested routing inside a page.
12. Test navigation, handle unavailable routes, and diagnose routing errors.

## 2. Backstage Routing Model

Backstage is an application composed from multiple plugins. One plugin should not need to know the URL at which another plugin is mounted. The routing system creates an indirection layer between where a link originates and where the target page is provided.

### 2.1 Four Core Concepts

| Concept | Meaning | Example |
|---|---|---|
| Path | Concrete path in the browser | `/catalog/default/component/payments-service` |
| Route | Rule matching a path and rendering a page/extension | `/catalog/:kind/:namespace/:name` |
| Route reference | Named reference to a route, not yet a concrete URL | `entityDetailsRouteRef` |
| Route binding | Rule connecting a caller plugin's external route to a target plugin's route | `catalog.createComponent -> scaffolder.createComponent` |

A `RouteRef` is an opaque value representing a navigation destination. It does not contain a URL for components to concatenate manually. When the app starts, Backstage resolves that reference into a path according to the app's route configuration.

### 2.2 Shared Responsibility Between Plugins and the App

- The plugin providing a page creates a route reference for that page.
- A plugin needing to navigate to a page belonging to another plugin creates an external route reference.
- The plugin instance publishes outgoing routes and provided routes.
- The app binds external routes to target routes.
- Components call `useRouteRef` to generate paths at runtime.

```mermaid
flowchart LR
  A["Catalog Plugin"] -->|"externalRoutes.createComponent"| X["ExternalRouteRef"]
  X --> B["App route binding"]
  B -->|"binds to"| C["Scaffolder Plugin"]
  C -->|"routes.createComponent"| D["Target RouteRef"]
  D --> E["Concrete path in app"]
  F["Catalog component"] -->|"useRouteRef"| X
  E --> G["Scaffolder page"]
```

Thanks to this reference layer, the app can change URLs or swap target pages without modifying every plugin that generates links.

## 3. Three Types of Route References

Backstage provides three main types of route references. Choose the right type based on the relationship between pages.

| Type | When to use | Has its own path? | Requires app binding? |
|---|---|---|---|
| `RouteRef` | Route provided by the current plugin, or internal page within the same plugin | Path is attached when the page is mounted | No external binding required |
| `SubRouteRef` | A child route nested under a parent route | Declares a path relative to the parent | No external binding required |
| `ExternalRouteRef` | Plugin wants to link to a page owned by another plugin | Target path unknown to caller | Yes, unless a valid default target exists |

### 3.1 Regular RouteRef

A plugin creates a `RouteRef` to represent a page or route it provides. Route references are typically declared in a dedicated file such as `src/routes.ts` to avoid circular imports between components and the plugin definition.

### 3.2 SubRouteRef

A subroute represents a path segment underneath a regular route or another subroute. It fits pages with child views such as overview, revisions, and attachments.

### 3.3 ExternalRouteRef

An external route represents a destination the plugin does not own. The plugin neither dictates the URL nor depends directly on the target plugin's package. The integrating app determines the actual route through bindings.

## 4. Defining Routes in the New Frontend System

The new frontend system uses routing APIs from `@backstage/frontend-plugin-api`. The example below creates a list page and an entity detail page for an internal Catalog plugin.

### 4.1 Declaring Route References

Create `src/routes.ts`:

```ts
import { createRouteRef } from '@backstage/frontend-plugin-api';

export const indexRouteRef = createRouteRef();

export const entityDetailsRouteRef = createRouteRef({
  params: ['kind', 'namespace', 'name'],
});
```

The detail route requires three path parameters. Parameter names in `params` must match the path declared by the page extension.

### 4.2 Attaching RouteRef to a Page Extension

Create page extensions using `PageBlueprint`:

```tsx
import {
  createFrontendPlugin,
  PageBlueprint,
} from '@backstage/frontend-plugin-api';

import {
  indexRouteRef,
  entityDetailsRouteRef,
} from './routes';

const catalogIndexPage = PageBlueprint.make({
  params: {
    path: '/entities',
    routeRef: indexRouteRef,
    loader: () =>
      import('./components/IndexPage').then(m => <m.IndexPage />),
  },
});

const entityDetailsPage = PageBlueprint.make({
  params: {
    path: '/entities/:kind/:namespace/:name',
    routeRef: entityDetailsRouteRef,
    loader: () =>
      import('./components/EntityDetailsPage').then(
        m => <m.EntityDetailsPage />,
      ),
  },
});

export const catalogPlugin = createFrontendPlugin({
  pluginId: 'internal-catalog',
  routes: {
    index: indexRouteRef,
    entityDetails: entityDetailsRouteRef,
  },
  extensions: [catalogIndexPage, entityDetailsPage],
});
```

`routeRef` binds the page extension to its reference. `routes` publishes the routes the plugin provides so other components or the app can reference them. `path` in `PageBlueprint` serves as the default path for the page in the app.

Placing route refs in `routes.ts` lets components reuse them without importing the plugin instance, reducing the risk of circular dependencies.

### 4.3 Linking to a Route in the Same Plugin

Inside the entity list component:

```tsx
import { useRouteRef } from '@backstage/frontend-plugin-api';
import { entityDetailsRouteRef } from '../routes';

export function IndexPage() {
  const getEntityDetailsPath = useRouteRef(entityDetailsRouteRef);

  const path = getEntityDetailsPath?.({
    kind: 'component',
    namespace: 'default',
    name: 'payments-service',
  });

  return path ? (
    <a href={path}>Open Payments Service</a>
  ) : null;
}
```

`useRouteRef` returns a URL generator function. That function accepts an object containing the parameters required by the route. If the route is unavailable, the return value may be `undefined`; check before rendering the link.

### 4.4 Reading Path Parameters in the Target Page

Inside the detail page component:

```tsx
import { useRouteRefParams } from '@backstage/frontend-plugin-api';
import { entityDetailsRouteRef } from '../routes';

export function EntityDetailsPage() {
  const { kind, namespace, name } = useRouteRefParams(
    entityDetailsRouteRef,
  );

  return (
    <main>
      <h1>{name}</h1>
      <p>Kind: {kind}</p>
      <p>Namespace: {namespace}</p>
    </main>
  );
}
```

Use `useRouteRefParams` when a page needs parameters defined on its route reference. Do not manually parse `window.location.pathname`, as that couples the component to a specific URL and breaks if the app changes routes.

## 5. Linking Two Plugins with ExternalRouteRef

Suppose Catalog wants to show a "Create Component" button leading to Scaffolder's creation page. Catalog should not import route paths or components from Scaffolder. Catalog only declares an external route describing the navigation intent.

### 5.1 Declaring an External Route in the Calling Plugin

In the Catalog package, create `src/routes.ts`:

```ts
import { createExternalRouteRef } from '@backstage/frontend-plugin-api';

export const createComponentExternalRouteRef =
  createExternalRouteRef();
```

In the plugin definition:

```tsx
import { createFrontendPlugin } from '@backstage/frontend-plugin-api';
import { createComponentExternalRouteRef } from './routes';

export const catalogPlugin = createFrontendPlugin({
  pluginId: 'catalog',
  externalRoutes: {
    createComponent: createComponentExternalRouteRef,
  },
  extensions: [
    // Catalog page extensions
  ],
});
```

`createComponent` is the key the app uses for binding. `createComponentExternalRouteRef` is the reference used by Catalog components.

### 5.2 Using an External Route in a Component

```tsx
import { useRouteRef } from '@backstage/frontend-plugin-api';
import { createComponentExternalRouteRef } from '../routes';

export function CatalogHeader() {
  const getCreateComponentPath = useRouteRef(
    createComponentExternalRouteRef,
  );

  return getCreateComponentPath ? (
    <a href={getCreateComponentPath()}>Create Component</a>
  ) : null;
}
```

The component only knows the link's intent is "create component". It does not need to know which path Scaffolder uses.

### 5.3 Target Plugin Exposes Its Route

Scaffolder exposes the component creation route on its plugin instance. Example of accessing the target route:

```ts
export const scaffolderPlugin = createFrontendPlugin({
  pluginId: 'scaffolder',
  routes: {
    createComponent: createComponentRouteRef,
  },
  extensions: [
    // Component creation page extension
  ],
});
```

The route name in this example is illustrative. When integrating real plugins, use the exact route key exported by your installed Scaffolder package version.

### 5.4 App Binds the Two Plugins

In an app using the new frontend system, configure bindings in `createApp`:

```tsx
import { createApp } from '@backstage/frontend-defaults';
import { catalogPlugin } from './plugins/catalog';
import scaffolder from '@backstage/plugin-scaffolder';

const app = createApp({
  bindRoutes({ bind }) {
    bind(catalogPlugin.externalRoutes, {
      createComponent: scaffolder.routes.createComponent,
    });
  },
});

export default app.createRoot();
```

The binding connects Catalog's `createComponent` key to Scaffolder's `createComponent` route. From there, `useRouteRef(createComponentExternalRouteRef)` resolves to the actual path to the Scaffolder page.

If the target plugin is not installed or the route is unbound, a required external route can prevent the app from resolving the link. If the destination might be absent in some deployments, design the external route as optional and hide the link when no target is present.

## 6. Default Targets and Optional External Routes

Not every app wants to manually configure the same bindings. A plugin can supply a sensible default target, while apps can override it when needed.

### 6.1 Default Target

```ts
import { createExternalRouteRef } from '@backstage/frontend-plugin-api';

export const createComponentExternalRouteRef =
  createExternalRouteRef({
    defaultTarget: 'scaffolder.createComponent',
  });
```

`defaultTarget` uses the `pluginId.routeId` format. The framework applies the default target when the target plugin and corresponding route exist in the app. The app can still change the binding.

Default targets provide good out-of-the-box integration, especially for community plugins used across many Backstage apps.

### 6.2 Optional External Routes

If a link is optional, declare:

```ts
export const documentationRouteRef = createExternalRouteRef({
  optional: true,
});
```

When the app does not bind this route, `useRouteRef(documentationRouteRef)` returns `undefined`. Components can omit the link or display a suitable message.

Optional routes fit cases where a plugin supports integrating with another plugin without forcing every app to install that target plugin.

### 6.3 Disabling a Binding

In route binding configuration, an app can assign `false` to an external route to disable that link. When a route is disabled, components using that route ref must handle the missing URL case.

Do not use optional routes to mask missing required configuration. If the app requires Scaffolder to complete a self-service workflow, missing bindings should be caught in configuration tests.

## 7. SubRouteRef and Multi-Level Page Structures

Subroutes break a page's route into smaller targets while preserving the relationship with the parent route.

### 7.1 Declaring Subroutes

```ts
import {
  createRouteRef,
  createSubRouteRef,
} from '@backstage/frontend-plugin-api';

export const docsRootRouteRef = createRouteRef();

export const docsDetailsRouteRef = createSubRouteRef({
  parent: docsRootRouteRef,
  path: '/details',
});

export const docsRevisionRouteRef = createSubRouteRef({
  parent: docsDetailsRouteRef,
  path: '/:revision',
});
```

A subroute path is relative to its direct parent. In this example, the revision route sits under the details route. If a subroute has path parameters, those parameters must appear in the subroute's path and are inherited along the parent chain.

### 7.2 Using Subroutes for Navigation

```tsx
import { useRouteRef } from '@backstage/frontend-plugin-api';
import { docsRevisionRouteRef } from '../routes';

export function RevisionLink() {
  const getRevisionPath = useRouteRef(docsRevisionRouteRef);
  const path = getRevisionPath?.({ revision: 'v2' });

  return path ? <a href={path}>View revision v2</a> : null;
}
```

When nesting subroutes, parameter names must be unique across the entire parent chain. Avoid re-declaring the same parameter name at two different levels.

### 7.3 When to Use Subroutes?

Use subroutes when:

- Sub-pages belong to the same functional area.
- URLs follow a clear parent/child hierarchy.
- Multiple components need to link directly to a sub-screen.
- You want to retain parent route parameters in child views.

If you only need an internal tab that is never linked to from other plugins, creating extra route references is unnecessary. Keep the structure as simple as actual needs require.

## 8. Route Parameters, Query Strings, and Hashes

Path parameters, query parameters, and hashes serve different purposes.

| Type | Example | Used for |
|---|---|---|
| Path parameter | `/entities/:kind/:namespace/:name` | Identifying resources or sub-pages |
| Query parameter | `?status=failed&page=2` | Filtering, pagination, display state |
| Hash | `#logs` | Position or anchor inside a page |

Route references declare path parameters to construct properly structured URLs. Query strings are usually managed via app location/search params or the page's router. Do not declare query keys as path parameters.

Example URL:

```text
/catalog/component/default/payments-service?tab=overview#owners
```

- `component`, `default`, `payments-service` are path segments.
- `tab=overview` is a query parameter.
- `owners` is a hash anchor.

In the new frontend system, use framework routing APIs such as `useAppLocation` and `useAppSearchParams` when reading app location or query state. Only use a router adapter if the page needs nested route trees or routing-library-specific APIs.

## 9. Defining Routes in the Old Frontend System

The old frontend system uses routing APIs from `@backstage/core-plugin-api`. Plugins define `RouteRef`, create routable extensions, and the app mounts extensions using React Router.

### 9.1 Declaring RouteRef

In `src/routes.ts`:

```ts
import { createRouteRef } from '@backstage/core-plugin-api';

export const rootRouteRef = createRouteRef({
  id: 'payments-root',
});

export const detailsRouteRef = createRouteRef({
  id: 'payments-details',
  params: ['paymentId'],
});
```

In the old frontend system, route references typically take an `id` for identification in config and error messages.

### 9.2 Creating a Routable Extension

In `src/plugin.ts`:

```tsx
import {
  createPlugin,
  createRoutableExtension,
} from '@backstage/core-plugin-api';

import { rootRouteRef } from './routes';

export const paymentsPlugin = createPlugin({
  id: 'payments',
  routes: {
    root: rootRouteRef,
  },
});

export const PaymentsPage = paymentsPlugin.provide(
  createRoutableExtension({
    name: 'PaymentsPage',
    component: () =>
      import('./components/PaymentsPage').then(m => m.PaymentsPage),
    mountPoint: rootRouteRef,
  }),
);
```

`mountPoint` binds the routable extension to the route reference. The page is lazy-loaded when needed.

### 9.3 Mounting Extensions in the App

In `App.tsx`, the app uses `FlatRoutes` and declares paths:

```tsx
import { FlatRoutes } from '@backstage/core-app-api';
import { Route } from 'react-router-dom';
import { PaymentsPage } from '@internal/plugin-payments';

const appRoutes = (
  <FlatRoutes>
    <Route path="/payments" element={<PaymentsPage />} />
  </FlatRoutes>
);
```

Place `appRoutes` directly inside the React tree created by Backstage's `AppProvider`, `AppRouter`, and `Root`. Do not wrap route extensions inside arbitrary intermediate components because the app needs to inspect the element tree to resolve route references. `/payments` is where the app mounts the extension. The plugin does not need to know which path the app chose if components use `useRouteRef(rootRouteRef)` to build links.

### 9.4 Creating Links in the Old Frontend System

```tsx
import { useRouteRef } from '@backstage/core-plugin-api';
import { rootRouteRef } from '../routes';

export function PaymentsLink() {
  const paymentsPath = useRouteRef(rootRouteRef);

  return <a href={paymentsPath()}>Payments</a>;
}
```

Old frontend apps can use Backstage's `Link` or React Router links depending on the component. The key principle is generating URLs from route refs instead of repeating path strings.

## 10. Linking Plugins in the Old Frontend System

The old frontend system also supports external route references. The calling plugin declares an `ExternalRouteRef`, and the app binds it to a route exposed by the target plugin.

### 10.1 Declaring an External Route

```ts
import { createExternalRouteRef } from '@backstage/core-plugin-api';

export const createServiceRouteRef = createExternalRouteRef({
  id: 'create-service',
  optional: true,
});
```

In the plugin definition:

```ts
export const catalogPlugin = createPlugin({
  id: 'catalog',
  externalRoutes: {
    createService: createServiceRouteRef,
  },
});
```

### 10.2 Binding Routes in the App

Example app created with legacy `createApp` from app-defaults:

```tsx
import { createApp } from '@backstage/app-defaults';
import { catalogPlugin } from '@internal/plugin-catalog';
import { scaffolderPlugin } from '@backstage/plugin-scaffolder';

const app = createApp({
  bindRoutes({ bind }) {
    bind(catalogPlugin.externalRoutes, {
      createService: scaffolderPlugin.routes.createComponent,
    });
  },
});
```

When binding, use the route maps from plugin instances. Do not import an individual route ref from the target package and manage mappings manually if the plugin already exposes routes via `routes`.

The old frontend system also supports static configuration in `app-config.yaml`:

```yaml
app:
  routes:
    bindings:
      catalog.createService: scaffolder.createComponent
```

Static configuration is convenient for app integrators but lacks compile-time type checking compared to TypeScript bindings. Pick only one binding approach for a given route to avoid confusing configuration.

## 11. Comparing Old and New Frontend Routing

| Aspect | Old frontend system | New frontend system |
|---|---|---|
| Route API package | `@backstage/core-plugin-api` | `@backstage/frontend-plugin-api` |
| Plugin definition | `createPlugin` | `createFrontendPlugin` |
| Page definition | `createRoutableExtension` | `PageBlueprint` |
| Attaching route to page | `mountPoint` | `routeRef` |
| Publishing routes | `routes` on plugin instance | `routes` on frontend plugin |
| External route | `createExternalRouteRef` | `createExternalRouteRef` |
| Using route in component | `useRouteRef` | `useRouteRef` |
| Mounting page | `FlatRoutes` and `Route` | Page extension composed by app |
| Binding | `bindRoutes` or `app.routes.bindings` | `bindRoutes` or `app.routes.bindings` |

API names look similar, but import sources and how pages mount differ. Do not mix `RouteRef`s created from both packages in the same plugin flow. When migrating a plugin, migrate route definitions, page extensions, external routes, and app bindings together.

## 12. App Routing vs. Internal Page Routers

The Backstage app manages browser history and cross-plugin navigation. A page may need its own router for sub-views, but that does not mean every page must instantiate its own router.

### 12.1 Use Framework Routing First

In the new frontend system, `useRouteRef`, `useRouteRefParams`, `useAppHref`, `useAppLocation`, and `useAppSearchParams` cover most navigation and URL-reading needs. They work even for pages without a specific router library.

Framework-managed paths must be app-absolute paths starting with `/` and excluding any deployment basename. Use route refs to generate paths according to route mounts instead of hard-coding paths.

### 12.2 When Is a Page Router Adapter Needed?

Only add an adapter when a page needs nested routes, outlets, or APIs specific to a routing library. Backstage provides adapters for React Router v6, React Router v7, and TanStack Router.

The adapter is rendered inside the lazy-loaded page component. Do not add a second adapter to an entity tab or card that is already rendered inside the parent page's route scope; doing so can skew relative route matching.

### 12.3 Avoid Mutating Browser History Directly

Do not call `window.history.pushState` or `replaceState` directly for navigation inside Backstage. That bypasses app history and can desynchronize the app's route state. Use route refs or the provided app navigation APIs.

## 13. Route Design Rules and Security

Route references are a navigation mechanism, not an access control mechanism.

- Do not rely on hiding links or unbinding routes as authorization for backend data.
- Backend APIs must still authenticate callers and check permissions on every operation.
- Enforce permissions on target pages and target APIs rather than assuming users only reach pages via menus.
- Do not put tokens or secrets in paths or query strings.
- Avoid embedding sensitive data in path parameters because URLs can appear in browser history, logs, and referrers.
- Use path parameters for stable identifiers, not large payloads.
- Use query parameters for non-sensitive filters; validate values on the page/backend.
- For external links leaving Backstage, clearly distinguish internal route references from external URLs.

If a route points to an optional page, components must handle the unbound-route case. If a route is required, test app startup to catch missing bindings prior to rollout.

## 14. Testing and Common Errors

### 14.1 Testing Checklist

1. Navigate directly to the page path and confirm the correct extension renders.
2. Generate links with `useRouteRef` and confirm URLs are accurate.
3. Test routes with path parameters using multiple values.
4. Confirm the target page reads parameters accurately.
5. Test external routes when bindings exist.
6. Test optional external routes when the target plugin is not installed.
7. Test app bindings changing targets without modifying the calling plugin.
8. Test nested subroutes and inherited parameters.
9. Test browser back/forward navigation and full page refresh.
10. Test deployment under a basename or reverse proxy prefix.
11. Verify backend permissions independently of link visibility.
12. Run app build/typecheck after modifying plugin routes.

### 14.2 Common Errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| Generated link is `undefined` or not rendered | Route absent in app or optional route unbound | Verify plugin is installed and route binding exists |
| App reports missing route binding on startup | Required external route has not been bound | Bind external route to target route or provide a default target |
| Clicking link opens the wrong page | Binding points to the wrong plugin route key | Check `externalRoutes` and `routes` of the plugin instances |
| Page does not receive parameters | `params` and `path` mismatch | Align parameter names between route ref and page path |
| TypeScript reports missing parameter | Route generator called without all keys | Pass an object containing all declared parameters |
| Intra-plugin links work but cross-plugin links fail | Route not published or external route unbound | Check `routes`, `externalRoutes`, and app bindings |
| Subroute produces wrong path | Absolute path used or wrong parent | Set path relative to the direct parent |
| Subroute parameter not received | Path missing parameter or duplicates parent param name | Inspect the entire parent chain |
| Imports cause circular dependency | Route refs declared inside plugin file and cross-imported by components | Extract a separate `routes.ts` file |
| New frontend page has broken relative links | Missing router adapter on a page needing nested routes | Use app-absolute route refs or add the appropriate adapter |
| Page refresh returns 404 | Reverse proxy/server lacks SPA fallback to Backstage app entry point | Configure SPA fallback and correct basename |
| Browser back/forward does not update UI | Direct `window.history` usage | Use Backstage routing/navigation APIs |
| Unauthorized user can still open URL directly | Only hid link in frontend | Enforce permissions at page/backend API |
| Old plugin fails after migration | Mixed `core-plugin-api` and `frontend-plugin-api` or dropped route mount | Migrate pages, refs, plugin instance, and bindings together |

## 15. Practice Lab: Linking Catalog and Scaffolder

### Context

DEVOPS_BACKSTAGE has two plugins:

- Catalog displays Component lists and entity detail pages.
- Scaffolder provides a page to create new Components.

The goal is to add a "Create Component" button in Catalog and link from Scaffolder back to the entity detail page after a task completes. App integrators must be able to change the target page without modifying the calling plugin's components.

### Part A — Publishing Target Routes

1. Check that the Scaffolder plugin instance publishes the component creation route via `routes`.
2. Identify the exact route key for your installed package version.
3. Verify Catalog's details route includes `kind`, `namespace`, and `name`.

### Part B — Creating the External Route from Catalog

1. Create `createComponentExternalRouteRef` in `routes.ts`.
2. Register it under `externalRoutes.createComponent`.
3. Use `useRouteRef` in the Catalog header.
4. Render the link only when the route generator returns a value.

### Part C — Binding in the App

1. Import the Catalog and Scaffolder plugin instances.
2. In `createApp`, bind `catalog.externalRoutes.createComponent` to Scaffolder's create Component route.
3. If using app config, declare the matching binding under `app.routes.bindings`.
4. Run the app and test the Create Component link.

### Part D — Navigating Back to Catalog Details

This part illustrates the new frontend system. In the old frontend system, current Composability documentation does not support parameterized `ExternalRouteRef` or binding an external route to a target route with path parameters; you need an alternative flow or a parameterless intermediate route.

1. Create an external route in Scaffolder with `kind`, `namespace`, and `name`.
2. Publish the external route via `scaffolder.externalRoutes`.
3. Bind it to `catalog.routes.entityDetails`.
4. After Scaffolder finishes creating the entity, invoke the route generator with all three parameters.
5. Verify the Catalog page opens the right entity.

### Part E — Testing Missing Plugin Scenarios

1. Remove the Create Component binding in a test environment.
2. If the route is optional, verify the link does not appear.
3. If the route is required, verify missing app configuration is detected.
4. Restore the binding and test browser refresh/back/forward.

### Completion Criteria

- Can define regular, sub, and external route refs.
- Properly attach `RouteRef` to page extensions.
- Generate links using `useRouteRef`.
- Pass and read path parameters accurately.
- Link Catalog with Scaffolder via external routes.
- Configure bindings in the app via TypeScript or YAML.
- Distinguish optional routes from required routes.
- Know when to use subroutes and page router adapters.
- Distinguish old and new frontend APIs.
- Do not use route visibility in place of backend authorization.

### Self-Check Questions

1. How does a route path differ from a `RouteRef`?
2. Why shouldn't a plugin hard-code another plugin's path?
3. How do `routes` and `externalRoutes` differ in role?
4. What is the app responsible for when binding external routes?
5. When is `createSubRouteRef` needed?
6. Where are path parameters declared?
7. What does `useRouteRef` return when an optional route is unbound?
8. What is the purpose of `defaultTarget`?
9. Why should route refs be placed in a `routes.ts` file?
10. How does the old frontend system use `mountPoint`?
11. When does a new frontend page need a router adapter?
12. Why is route binding not authorization?

## 16. References

- [Backstage — Frontend Routes](https://backstage.io/docs/frontend-system/architecture/routes/)
- [Backstage — Frontend Plugin Architecture](https://backstage.io/docs/frontend-system/architecture/plugins/)
- [Backstage — Choose a Router for a Page](https://backstage.io/docs/frontend-system/building-plugins/page-routers/)
- [Backstage — Plugin Development (Old Frontend System)](https://backstage.io/docs/plugins/plugin-development/)
- [Backstage — Composability System (Old Frontend System)](https://backstage.io/docs/plugins/composability/)
- [Backstage — createRouteRef API](https://backstage.io/api/stable/functions/_backstage_frontend-plugin-api.index.createRouteRef.html)
- [Backstage — useRouteRef API](https://backstage.io/api/stable/functions/_backstage_frontend-plugin-api.index.useRouteRef.html)
- [Backstage — createExternalRouteRef API](https://backstage.io/api/next/functions/_backstage_core-plugin-api.index.createExternalRouteRef.html)

> **Version note:** New frontend system examples use `@backstage/frontend-plugin-api`, `PageBlueprint`, and `createFrontendPlugin`; old frontend system examples use `@backstage/core-plugin-api`, `createPlugin`, and `createRoutableExtension`. Exact route keys and exports of third-party plugins must be verified against the installed package versions. This lesson focuses on defining and linking routes; a dedicated Content QA pass has not yet been performed.
