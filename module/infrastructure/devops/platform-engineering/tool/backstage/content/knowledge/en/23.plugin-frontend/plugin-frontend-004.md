# Choosing the Right Extension Blueprint, Configuration, or Override

> **Module:** DEVOPS_BACKSTAGE  
> **Chapter:** Frontend Plugins  
> **Objective:** Choose the right Backstage Frontend System extensibility mechanism when customizing the portal UI. This lesson distinguishes extension blueprints, extension configuration, `makeWithOverrides`, extension overrides, and plugins/frontend modules; it guides you through identifying extension IDs, installing, and verifying changes in the application.

## 1. Starting from the Customization Need

The new Backstage Frontend System builds applications from plugins and extensions. A plugin packages functionality; an extension contributes a specific part to the app tree, such as a page, tab, card, API, navigation item, or wrapper. A blueprint provides a typed template for one kind of extension so plugins and apps create extensions following the same contract.

When customizing the DEVOPS_BACKSTAGE UI, describe precisely what needs to change:

- Changing an existing value such as title, icon, path, layout, or display list?
- Adding a new page, tab, card, API, or standalone component?
- Adding a new input or setting to an extension created from a blueprint?
- Replacing an existing extension's implementation because configuration and inputs are insufficient?
- Replacing an entire plugin, disabling an extension, or adding an extension to an existing plugin?

The answer determines which mechanism to use. Choosing the wrong mechanism often adds unnecessary complexity: for example, replacing the entire Search page just to customize how one result renders, or writing an override when the extension already exposes a configuration setting for that exact need.

## 2. Distinguishing Plugins, Extensions, Blueprints, and Frontend Modules

| Concept | Role | Example |
| --- | --- | --- |
| Plugin | Packages a group of features and related extensions | Catalog, Search, TechDocs |
| Extension | A unit contributing to the app's UI or API tree | `page:catalog`, card on entity page |
| Extension blueprint | Template for creating extensions of the same kind with typed parameter APIs | `PageBlueprint`, `EntityCardBlueprint` |
| Frontend module | Custom extension bundle attached to an installed plugin | Module adding or overriding the Search page |
| Extension configuration | Settings exposed by an extension in its config schema | Changing `path` or `title` |
| Extension override | Creating an extension with the same identity to modify an existing one | Replacing the Catalog page loader |

An extension has an attachment point, inputs, outputs, config schema, and factory. A parent extension receives outputs from child extensions through corresponding inputs. Therefore, a card intending to appear on the Catalog entity page must attach to the right page/input and provide the exact output type required by that input.

Blueprints are higher-level abstractions over `createExtension`. Backstage supplies many specialized blueprints so plugin authors do not have to manually declare every attachment point, output, and factory. Only use `createExtension` directly when you genuinely need a low-level extension not covered by built-in blueprints.

## 3. Rules for Selecting a Customization Mechanism

Backstage documentation recommends using the least invasive mechanism that satisfies the requirement:

| Requirement | Appropriate mechanism | Reason |
| --- | --- | --- |
| Change a setting already exposed by the extension | `app.extensions` in `app-config.yaml` | No new code required |
| Add a new page, theme, API, or standalone extension | Blueprint and frontend module/plugin | Creates a new contribution following an existing contract |
| Create multiple extensions of the same kind | Blueprint `.make()` | Reuses a typed template |
| Add config/inputs when creating an extension from a blueprint | `.makeWithOverrides()` | Keeps the original blueprint while extending integration points |
| Change existing extension behavior when config/inputs fall short | `.override()` or `plugin.withOverrides()` | Preserves the rest of the plugin |
| Customize multiple extensions belonging to the same plugin | `plugin.withOverrides()` or frontend module | Packages changes per plugin |
| App uses the old frontend system | Equivalent legacy mechanism or phased migration | NFS blueprints/overrides do not directly replace legacy wiring |

Inspect the plugin's README and API before writing an override. Many plugins already expose extension inputs for adding content, renderers, or cards. Using designed extension points is usually far easier to maintain than replacing the entire parent extension.

The decision flow can be summarized as follows:

~~~mermaid
flowchart TD
  Need["Identify what needs customizing"]
  Setting{"Does the extension already expose a setting?"}
  New{"Need to add an independent extension?"}
  Blueprint{"Is a suitable blueprint available?"}
  Existing{"Need to replace an existing extension?"}
  Config["Configure app.extensions"]
  Make["Blueprint .make()"]
  MakeOverrides["Blueprint .makeWithOverrides()"]
  Override[".override() / plugin.withOverrides()"]
  Legacy["Check old frontend system / hybrid"]
  Need --> Setting
  Setting -->|Yes| Config
  Setting -->|No| New
  New -->|Yes| Blueprint
  Blueprint -->|Yes| Make
  Blueprint -->|Need extra input/config| MakeOverrides
  Blueprint -->|No| MakeOverrides
  New -->|No| Existing
  Existing -->|Yes| Override
  Existing -->|No| Legacy
~~~

## 4. Finding Blueprints and Configurations Supported by a Plugin

Blueprints are usually exported as `<Kind>Blueprint`, such as `PageBlueprint`, `SubPageBlueprint`, `ApiBlueprint`, or `EntityCardBlueprint`. Search for `*Blueprint` exports in Backstage API packages or a plugin's `*-react` package.

Common blueprint groups:

| Package | Blueprint/extension | Used for |
| --- | --- | --- |
| `@backstage/frontend-plugin-api` | `PageBlueprint` | Creating pages and routes |
| `@backstage/frontend-plugin-api` | `SubPageBlueprint` | Creating tabs/sub-pages inside a page |
| `@backstage/frontend-plugin-api` | `ApiBlueprint` | Registering Utility API factories |
| `@backstage/frontend-plugin-api` | `PluginHeaderActionBlueprint` | Adding actions to a plugin's header |
| `@backstage/frontend-plugin-api` | `PluginWrapperBlueprint` | Wrapping plugin content with a provider/wrapper |
| `@backstage/plugin-app-react` | `SignInPageBlueprint` | Replacing the sign-in page |
| `@backstage/plugin-app-react` | `SwappableComponentBlueprint` | Replacing a swappable component implementation |

This list contains common examples; plugins may export custom blueprints for entity cards, search results, tabs, or widgets. Check the exact package version in use because exports and blueprint parameters can change across releases.

## 5. Using Configuration When Extensions Expose Settings

An extension can declare a `configSchema` using libraries supporting Standard Schema and JSON Schema, such as Zod. The schema validates runtime values and provides defaults. The app passes configuration keyed by extension ID in `app-config.yaml`.

Example navigation extension with a `title` setting:

~~~typescript
import { z } from 'zod';
import { createExtension, coreExtensionData } from '@backstage/frontend-plugin-api';

const navigationExtension = createExtension({
  namespace: 'app',
  name: 'nav',
  configSchema: {
    title: z.string().default('Sidebar Title'),
  },
  output: [coreExtensionData.reactElement],
  factory({ config }) {
    return [
      coreExtensionData.reactElement(
        <nav>
          <span>{config.title}</span>
        </nav>,
      ),
    ];
  },
});
~~~

The extension has namespace `app` and name `nav`, so its ID is `app/nav`. You can change `title` without altering the factory:

~~~yaml
app:
  extensions:
    - app/nav:
        config:
          title: Backstage
~~~

For the Tech Radar plugin, documentation examples use the ID `page:tech-radar` to configure `path`:

~~~yaml
app:
  extensions:
    - page:tech-radar:
        config:
          path: /technology-radar
~~~

Only fields declared in the config schema can be configured. If you need behavior not yet exposed by the schema, first check whether the plugin supports extension inputs or other settings.

## 6. Enabling, Disabling, and Conditioning Extensions

An extension can be enabled or disabled via configuration. For instance, to disable the Catalog page extension entirely:

~~~yaml
app:
  extensions:
    - page:catalog: false
~~~

Disabling an extension means it is not instantiated and its parent receives no output from it. This removes the extension from the app tree; if you only want to hide a navigation item while keeping the route active, customize navigation not to render that item.

Extensions can also be declared disabled by default in code and then selectively enabled per environment. This is useful when multiple options attach to the same point but only certain choices should be active.

You can use an `if` predicate to enable an extension based on feature flags or permissions:

~~~typescript
const experimentalPage = PageBlueprint.make({
  params: {
    path: '/experimental',
    loader: () =>
      import('./ExperimentalPage').then(m => <m.ExperimentalPage />),
  },
  if: {
    featureFlags: { $contains: 'experimental-features' },
  },
});
~~~

Conditions can be combined with `$all`, `$any`, and `$not`. Permission predicates can use the `permission#action` format to check a specific action. Conditions are evaluated when the app tree is prepared; if feature flags or permissions change, the app must be re-prepared/reloaded to update the extension tree.

Frontend visibility conditions do not replace backend authorization. Sensitive APIs and data must still be protected by server-side permission policies.

## 7. Adding a New Page with PageBlueprint

If your goal is creating a new standalone page, use `PageBlueprint.make()`:

~~~tsx
import { PageBlueprint, createFrontendPlugin } from '@backstage/frontend-plugin-api';

const operationsPage = PageBlueprint.make({
  params: {
    path: '/operations',
    loader: () =>
      import('./components/OperationsPage').then(m => <m.OperationsPage />),
  },
});

export default createFrontendPlugin({
  pluginId: 'operations',
  title: 'Operations',
  extensions: [operationsPage],
});
~~~

In this example, the `operations` plugin provides a page with path `/operations`. The page is lazy-loaded through `loader`, ensuring the component is fetched only when a user opens the page.

When a page belongs to an internally developed plugin, place the extension inside that plugin. If the page is an app-specific customization that does not need to be distributed as an independent plugin, package the extension inside a frontend module attached to the `app` plugin.

Page extensions register themselves with app routes and typically generate navigation items from the plugin's title/icon. You do not need to manually add a legacy `SidebarItem` just to display the new page.

## 8. Adding App-Specific Extensions with Frontend Modules

A frontend module is a feature containing extensions attached to an installed plugin. For example, an app needing a custom app-level internal page:

~~~tsx
import {
  PageBlueprint,
  createFrontendModule,
} from '@backstage/frontend-plugin-api';

const platformRunbooksPage = PageBlueprint.make({
  params: {
    path: '/platform-runbooks',
    loader: () =>
      import('./PlatformRunbooksPage').then(m => <m.PlatformRunbooksPage />),
  },
});

const platformRunbooksModule = createFrontendModule({
  pluginId: 'app',
  extensions: [platformRunbooksPage],
});
~~~

Install the module in the app:

~~~tsx
import { createApp } from '@backstage/frontend-defaults';
import platformRunbooksModule from './modules/platformRunbooks';

const app = createApp({
  features: [platformRunbooksModule],
});

export default app.createRoot();
~~~

`pluginId` is the plugin to which the module contributes extensions. That plugin must be installed in the app for the module to load. For app-level extensions, use plugin ID `app`; for modules adding a tab to Catalog or overriding Search, use the corresponding plugin ID.

A frontend module can bundle multiple extensions belonging to the same plugin, share an `if` condition, and have dedicated ownership in the workspace.

## 9. Using .make() or .makeWithOverrides()?

`.make()` is the simplest choice when the blueprint's built-in parameters suffice:

~~~typescript
const runbookPage = PageBlueprint.make({
  params: {
    path: '/runbooks',
    loader: () => import('./RunbooksPage').then(m => <m.RunbooksPage />),
  },
});
~~~

Use `.makeWithOverrides()` when you need to add a config schema, inputs, or logic computing parameters from context. For example, a page supporting `grid` or `rows` layout and accepting extra content from a child extension:

~~~tsx
import { z } from 'zod';
import {
  PageBlueprint,
  createExtensionInput,
  coreExtensionData,
} from '@backstage/frontend-plugin-api';

const configurablePage = PageBlueprint.makeWithOverrides({
  configSchema: {
    layout: z.enum(['grid', 'rows']).default('grid'),
  },
  inputs: {
    content: createExtensionInput([coreExtensionData.reactElement], {
      singleton: true,
      optional: true,
    }),
  },
  factory(originalFactory, { config, inputs }) {
    return originalFactory({
      path: '/runbooks',
      loader: () =>
        import('./RunbooksPage').then(m => (
          <m.RunbooksPage
            layout={config.layout}
            extraContent={inputs.content?.get(coreExtensionData.reactElement)}
          />
        )),
    });
  },
});
~~~

Here the original blueprint factory still creates the Page extension; `makeWithOverrides` adds the setting and input before passing parameters to the original factory. Use this approach when creating a new extension from a blueprint while extending that extension's contract.

`makeWithOverrides` is not how you replace an extension already installed by another plugin. To modify an existing extension, obtain the original extension and use `.override()` or `plugin.withOverrides()`.

## 10. Overriding Existing Extensions When Configuration Is Not Enough

Every extension created with `createExtension` or a blueprint has an `.override()` method. This method creates a new extension with the same identity to replace the original extension when installed in the same app; it does not mutate the original extension object.

Example replacing the Catalog page loader while keeping its route and other config:

~~~tsx
import catalogPlugin from '@backstage/plugin-catalog/alpha';

const customCatalogPage = catalogPlugin
  .getExtension('page:catalog')
  .override({
    factory(originalFactory) {
      return originalFactory({
        loader: () =>
          import('./CustomCatalogPage').then(m => <m.CustomCatalogPage />),
      });
    },
  });
~~~

`originalFactory` allows you to preserve original outputs and behavior provided by the extension. In this example, only the loader component is replaced. If no changes are needed, you can forward the original factory output directly.

Keep overrides small and purposeful. If only changing `path`, use config. If adding a new page, create a separate page extension. Only replace the Catalog page loader when you truly intend to replace that page's implementation.

## 11. Preserving Original Outputs and Inputs When Overriding

An override factory can call `originalFactory()` to obtain the initial output, then add to or replace outputs. For example, wrapping the original React element:

~~~tsx
const decoratedExtension = originalExtension.override({
  factory(originalFactory) {
    const originalOutput = originalFactory();
    const originalElement = originalOutput.get(coreExtensionData.reactElement);

    return [
      ...originalOutput,
      coreExtensionData.reactElement(
        <section className="portal-extension-frame">
          {originalElement}
        </section>,
      ),
    ];
  },
});
~~~

When the same extension data reference is returned multiple times, the last output for that reference takes effect. Thus, appending a new output can replace an earlier output of the same reference; understand the parent's contract before doing so.

An override can declare new inputs. Existing inputs are preserved; the override factory can read the new inputs and pass them into the component. When calling the original factory with a modified context, forward the original inputs you wish to retain.

If you replace the entire output declaration, you must re-declare every output you need to forward. If you omit an input from the context passed to the original factory, the original extension will not receive that input. This is a common source of bugs when overriding extensions that accept multiple child contributions.

## 12. Overriding Configuration and Blueprint Parameters

When an extension is created from a blueprint, `.override()` can modify the initially provided blueprint params. For example, replacing the component loader while keeping the path:

~~~tsx
const originalPage = PageBlueprint.make({
  params: {
    path: '/example',
    loader: () =>
      import('./ExamplePage').then(m => <m.ExamplePage />),
  },
});

const replacementPage = originalPage.override({
  params: {
    loader: () =>
      import('./CustomExamplePage').then(m => <m.CustomExamplePage />),
  },
});
~~~

You can also pass new params when invoking `originalFactory` inside an override factory. New params are merged with the initial blueprint params.

An override can also add new config schema fields. New fields merge with the existing schema; do not re-declare already existing fields. When passing a new config object to `originalFactory`, note that the passed config object replaces the entire processed config of the original factory—it does not merge automatically with the old config and does not re-apply schema defaults.

Therefore, if an override replaces the config context, explicitly forward all original values you need to retain along with the new values.

## 13. Installing Overrides via plugin.withOverrides()

When customizing a plugin, `plugin.withOverrides()` creates a copy of the plugin with added or overridden extensions. This is the recommended way to install extension overrides in an app.

Example overriding the Catalog plugin:

~~~tsx
import catalogPlugin from '@backstage/plugin-catalog/alpha';

const customizedCatalogPlugin = catalogPlugin.withOverrides({
  extensions: [
    catalogPlugin.getExtension('page:catalog').override({
      factory(originalFactory) {
        return originalFactory({
          loader: () =>
            import('./CustomCatalogPage').then(m => <m.Page />),
        });
      },
    }),
  ],
});
~~~

Then pass `customizedCatalogPlugin` to `features` in `createApp`, or export it from an internal package for the app to import. Overridden extensions merge with the plugin's original extensions.

You can create new extensions with blueprints or `createExtension` and pass them into `withOverrides`. If a new extension has the same kind, namespace, and name as an existing one, it forms the same extension ID and can override that extension.

If you only want to add a custom module without creating a modified plugin copy, `createFrontendModule({ pluginId, extensions })` is also an appropriate choice.

## 14. Understanding Extension IDs Before Overriding

Extension IDs are formed from `kind`, `namespace`, and `name`. General format:

~~~text
[kind:]namespace[/name]
~~~

Examples:

| Kind | Namespace | Name | Extension ID |
| --- | --- | --- | --- |
| `page` | `catalog` | — | `page:catalog` |
| `page` | `search` | — | `page:search` |
| `page` | `app` | `runbooks` | `page:app/runbooks` |
| `entity-card` | `catalog` | `about` | `entity-card:catalog/about` |

Extensions provided by a plugin default their namespace to the plugin ID. When overriding, the new extension must share the exact identity to be recognized as replacing the old extension.

Do not rename extensions arbitrarily. Changing the namespace or name creates a new extension instead of overriding the old one, causing the app to render both pages/cards or encounter route conflicts.

An app can only have one extension per ID. If multiple extensions with the same ID are installed, the outcome can be an error or one extension overwriting the other according to app precedence rules.

## 15. Combining Feature Discovery and Explicit Imports

In the New Frontend System, an app can automatically discover plugins from installed packages:

~~~yaml
app:
  packages: all
~~~

With this configuration, plugins added to the workspace can be installed automatically without manual imports. When you need exact control over which features load or when feature discovery is disabled, import plugins explicitly:

~~~tsx
import { createApp } from '@backstage/frontend-defaults';
import searchPlugin from '@backstage/plugin-search/alpha';

const app = createApp({
  features: [searchPlugin],
});

export default app.createRoot();
~~~

If the same plugin is both auto-discovered and explicitly imported, the app deduplicates by plugin ID and gives precedence to the explicit import. This matters when a package exports a legacy plugin at the root while the New Frontend System version lives at the `/alpha` subpath.

Before writing an override, verify which plugin entrypoint the app is loading. If you override a legacy plugin while the app loads `/alpha`, the new extension will not take effect as expected.

## 16. Legacy Frontend System Apps and Hybrid Mode

Examples using `PageBlueprint`, `createFrontendModule`, `app.extensions`, and `plugin.withOverrides` belong to the New Frontend System. Legacy apps use `createApp` from `@backstage/app-defaults`, `createRoutableExtension`, JSX routes, and legacy helpers.

Do not apply `app.extensions` syntax to an app that is not yet running the New Frontend System. For legacy apps:

- Check the plugin README and legacy installation instructions.
- Page routes are usually wired in `packages/app/src/App.tsx`.
- Entity page contributions are usually added to `EntityPage.tsx`.
- Plugins may require `createRoutableExtension` and route refs.
- Check whether the plugin version supports the New Frontend System yet.

Backstage supports a two-phase migration: enable hybrid mode with minimal changes, then gradually move plugins and routes to extensions. Do not stay in hybrid mode long term because compatibility helpers and legacy support are scheduled for removal along the framework roadmap.

During hybrid mode, feature discovery may detect new plugins while legacy routes sharing the same plugin ID still take precedence. When migrating a plugin, move all of its routes, verify the new version works, and then delete the legacy wiring.

## 17. Common Mistakes When Choosing a Mechanism

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `app.extensions` does not change UI | App uses old frontend system or wrong extension ID | Verify frontend system and extension ID |
| Config rejected | Field absent from `configSchema` or wrong type | Read schema and plugin README |
| New extension does not appear | Module/plugin not installed or wrong `pluginId` | Check feature registration and plugin dependency |
| Duplicate pages | Created a new extension with mismatched identity or legacy route remains | Check extension ID, routes, and plugin registration |
| Override has no effect | Wrong kind/namespace/name or app loads a different plugin entrypoint | Check `getExtension()` and `/alpha` export |
| Override drops child cards/tabs | Original inputs not forwarded | Forward inputs required by the original factory |
| Override loses outputs | Replaced output declaration without re-declaring original outputs | Declare and forward required outputs |
| Original config lost after override | Passed a new config object replacing validated config | Forward all original values needed |
| Module not loaded | Target plugin not installed | Install target plugin or check feature discovery |
| Permission-gated extension stops app startup | Permission backend error or permission denied | Check policy/backend; conditions evaluate when app tree is prepared |
| Page hidden from sidebar but URL still reachable | Only hid nav item | Disable the page extension to remove the route; enforce backend authorization for data |
| Legacy plugin still shows up | Feature discovery picks legacy default export | Import `/alpha` entrypoint and verify precedence |

## 18. Practice Lab: Customizing the Portal Using Three Mechanisms

### Scenario

DEVOPS_BACKSTAGE wants to change the Tech Radar path, add a custom runbooks page, and replace the Catalog index implementation with a custom UI.

### Step 1 — Change Tech Radar Path via Config

The Tech Radar extension exposes a `path` setting, so configuration alone is sufficient:

~~~yaml
app:
  extensions:
    - page:tech-radar:
        config:
          path: /technology-radar
~~~

Check the plugin version's schema before using it. If another extension lacks a `path` field in its schema, do not add the field to config and expect the framework to accept it.

### Step 2 — Add a Standalone Runbooks Page via Blueprint

~~~tsx
const runbooksPage = PageBlueprint.make({
  params: {
    path: '/runbooks',
    loader: () =>
      import('./RunbooksPage').then(m => <m.RunbooksPage />),
  },
});

const runbooksModule = createFrontendModule({
  pluginId: 'app',
  extensions: [runbooksPage],
});
~~~

Register `runbooksModule` in the app's `features` and verify the `/runbooks` route works.

### Step 3 — Override the Catalog Page When Replacing Implementation

~~~tsx
import catalogPlugin from '@backstage/plugin-catalog/alpha';

const customCatalog = catalogPlugin.withOverrides({
  extensions: [
    catalogPlugin.getExtension('page:catalog').override({
      factory(originalFactory) {
        return originalFactory({
          loader: () =>
            import('./CustomCatalogPage').then(m => <m.Page />),
        });
      },
    }),
  ],
});
~~~

Register `customCatalog` in `features` instead of the original Catalog plugin. Ensure the app does not install two independent Catalog instances simultaneously and that old routes do not conflict.

### Step 4 — Verify

- Verify the Catalog page at the new path.
- Verify the Runbooks page appears in navigation.
- Verify the Catalog index renders the custom implementation.
- Verify entity pages, linked routes, and Catalog features still work.
- Inspect browser console and backend API calls when loading pages.
- Test the app with feature discovery both enabled and disabled if both setups are supported.

### Test Matrix

| Test case | Expected result |
| --- | --- |
| Config changes a field in schema | Extension receives the new value |
| Config uses a field not in schema | Validation reports an error |
| Blueprint creates a new page with unique ID | New page installs independently |
| Module attaches to an uninstalled plugin | Module does not load as expected |
| Override uses exact extension ID | Original extension is replaced |
| Override forwards original outputs/inputs | Child contributions and contracts are preserved |
| Override replaces outputs but drops original output | Parent loses required data |
| Feature discovery and explicit import share plugin ID | Explicit import takes precedence |
| App uses legacy frontend system | NFS config does not apply automatically |
| Page only hidden from nav | Route may still exist |

## 19. Pre-Merge Checklist for Customizations

- [ ] Confirm whether the app uses New Frontend System, old system, or hybrid mode.
- [ ] Identify the exact plugin package and entrypoint installed.
- [ ] Read the plugin README/API and check version compatibility.
- [ ] Determine the extension ID from kind, namespace, and name.
- [ ] Inspect the extension config schema before adding `app.extensions`.
- [ ] Use config for settings already exposed.
- [ ] Use blueprints for new pages, tabs, cards, APIs, or extensions.
- [ ] Use `makeWithOverrides` when creating a new extension from a blueprint needing extra config/inputs.
- [ ] Use `override` when replacing an existing extension beyond config/input capabilities.
- [ ] Use `plugin.withOverrides` to package plugin overrides.
- [ ] Use frontend modules when adding app-level or module-specific extensions.
- [ ] Module `pluginId` points to an installed plugin.
- [ ] Overrides preserve required original inputs/outputs.
- [ ] New config does not accidentally wipe out validated values of the original factory.
- [ ] No duplicate extension IDs or conflicting routes are introduced.
- [ ] Verify feature discovery and explicit import precedence.
- [ ] Test feature flag/permission predicates if applicable.
- [ ] Do not rely on frontend visibility conditions in place of backend authorization.
- [ ] Test routes, navigation, entity pages, and plugin interactions.
- [ ] Have a plan to remove compatibility helpers and legacy wiring if in hybrid mode.

## References

- [Backstage — Frontend System: Extensions](https://backstage.io/docs/frontend-system/architecture/extensions/): extension structure, IDs, inputs, outputs, config schemas, disabling, and conditions.
- [Backstage — Extension Blueprints](https://backstage.io/docs/frontend-system/architecture/extension-blueprints/): `make`, `makeWithOverrides`, and creating blueprints.
- [Backstage — Extension Overrides](https://backstage.io/docs/frontend-system/architecture/extension-overrides/): overriding factories, params, inputs, outputs, and installing overrides.
- [Backstage — Frontend Plugins](https://backstage.io/docs/frontend-system/architecture/plugins/): plugin creation, `plugin.withOverrides`, extension registration, and feature discovery.
- [Backstage — Common Extension Blueprints](https://backstage.io/docs/frontend-system/building-plugins/common-extension-blueprints/): built-in blueprints in the frontend framework and plugin packages.
- [Backstage — Configuring App with Plugins](https://backstage.io/docs/getting-started/configure-app-with-plugins/): installing plugins, feature discovery, and extension configuration.
- [Backstage — Migrating Apps](https://backstage.io/docs/frontend-system/building-apps/migrating/): choosing customization mechanisms and migrating old frontend systems to hybrid/NFS.

> **Version note:** The New Frontend System is the default for new Backstage apps, though many existing apps still use the old frontend system or hybrid mode. Syntax, blueprint exports, and plugin entrypoints should be verified against the versions in your lockfile. This lesson focuses on the New Frontend System; legacy notes only describe compatibility boundaries and migration paths.
