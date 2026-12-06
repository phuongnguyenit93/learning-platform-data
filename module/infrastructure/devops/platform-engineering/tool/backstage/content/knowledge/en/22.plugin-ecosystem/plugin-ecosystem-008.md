# Removing Plugins and Assessing Remaining Data, Config, and Integrations

## Learning Objectives

After this lesson in the **Plugin Ecosystem** chapter of **DEVOPS_BACKSTAGE**, you will be able to:

1. Distinguish temporarily disabling an extension, uninstalling a frontend plugin, removing a backend plugin/module, and cleaning up data after retirement.
2. Inventory packages, extensions, routes, API factories, backend registrations, permissions, and integrations used by a plugin.
3. Identify dependent packages and remaining consumers before deleting a dependency.
4. Remove plugins cleanly in both the new frontend system and legacy apps.
5. Remove backend plugins or modules from the backend system and strip plugin-specific configuration.
6. Assess remaining Catalog annotations, Scaffolder actions, Search indexes, databases, object storage, and external resources.
7. Inspect shared integrations to avoid deleting credentials or configuration still used by other plugins.
8. Build, test, deploy, and verify Backstage functionality after removal.
9. Plan rollbacks, archiving, and data deletion according to owners, retention policies, and organizational change processes.

## 1. Why Is a Plugin Removal Process Needed?

The plugin ecosystem allows DEVOPS_BACKSTAGE to expand as needs evolve. A plugin can provide standalone pages, entity tabs, cards, API clients, backend endpoints, scheduled tasks, permissions, database tables, or connectors to external systems.

Over time, needs change:

- A tool is replaced by a different platform.
- A plugin is no longer maintained or is incompatible with newer Backstage versions.
- Two plugins present duplicate data.
- A capability is consolidated into another plugin.
- Teams no longer use legacy dashboards or integrations.
- An experimental plugin does not graduate to production.

Deleting a package without checking registration points and remaining data can prevent Backstage from building, stop the backend from booting, break routes, leave entity pages missing components, or leave sensitive data sitting in databases and object storage.

For instance, when removing a SonarQube plugin from the portal:

- Frontend cards and routes may need removal.
- Backend modules and API tokens may no longer be needed.
- Project key annotations in the Catalog may become stale metadata.
- SonarQube projects and analysis results in the source system still persist.
- An API factory or proxy config might still be used by another plugin.

Therefore, removing a plugin requires reviewing source code, configuration, dependencies, data, and related integrations.

## 2. Distinguishing Disable, Uninstall, and Data Cleanup

These three operations serve different goals:

| Operation | What changes? | Example | Is data deleted? |
| --- | --- | --- | --- |
| Disable extension | Turns off a frontend page/card/tab | Hide a page in the new frontend system | No |
| Uninstall plugin | Removes packages and registrations from app/backend | Remove frontend package, backend module, and code wiring | Usually no |
| Data cleanup | Deletes or archives plugin-generated data | Clean up dedicated tables, indexes, or caches | Potentially; needs a separate plan |

Disabling is typically a reversible trial step. Uninstalling removes the ability to run the plugin in the application. Data cleanup handles lingering resources after the plugin has stopped running.

Never use hiding a page as a substitute for authorization. If a frontend extension is disabled while the backend endpoint remains active, the endpoint can still be invoked directly. Conversely, removing a frontend package does not stop a backend plugin.

### 2.1. Temporarily Disabling Extensions Before Uninstalling

In the new frontend system, you can disable an extension via `app-config.yaml`:

~~~yaml
app:
  extensions:
    - page:example: false
~~~

The example above disables the page extension with that ID. Always obtain the exact extension ID from the actual plugin; never guess it from the package name.

Disabling is useful for confirming:

- Do users still need that page/card/tab?
- Do other components depend on the extension?
- Do navigation menus still link to the route?
- Is there feedback from owners or user groups?

Backstage docs describe toggling extensions via configuration. The extension remains in the package and can still be loaded by the app. Once you decide to uninstall, remove the package or manual registration along with its wiring.

### 2.2. Do Not Confuse Package `exclude` with Uninstalling

Feature discovery supports `include`/`exclude` for packages in `app-config.yaml`. `exclude` stops a package from being auto-discovered, yet the dependency stays in `packages/app/package.json`.

Use `exclude` only to control feature discovery in specific scenarios. If your goal is to remove the plugin from the app, remove the dependency from its owning workspace and strip any remaining manual registrations.

## 3. Inventorying Before Removal

Do not start by deleting packages. First map everywhere the plugin is used.

### 3.1. Identifying Packages Belonging to the Plugin

A plugin can span multiple packages:

| Package type | Example name | Role |
| --- | --- | --- |
| Frontend plugin | `@backstage/plugin-example` | Pages, cards, tabs, or frontend extensions |
| Frontend React helpers | `@backstage/plugin-example-react` | Hooks, predicates, components, or APIs for frontend |
| Backend plugin | `@backstage/plugin-example-backend` | Backend services and HTTP endpoints |
| Backend module | `@backstage/plugin-example-backend-module-foo` | Extends another backend plugin |
| Common library | `@backstage/plugin-example-common` | Shared types, API contracts, or utilities |
| Backend node library | `@backstage/plugin-example-node` | Helpers running in the backend |
| Frontend module | `@internal/plugin-example` | Extensions or customizations for the frontend system |

Package names are reference conventions. Community plugins may use custom namespaces, combine frontend/backend into one package, or ship multiple modules. Read each workspace's `package.json` to verify the exact packages installed.

### 3.2. Finding Frontend Registration Points

Check:

- `packages/app/package.json`.
- `App.tsx` or `createApp` features.
- `EntityPage`, `EntityLayout.Route`, `EntitySwitch`.
- `FlatRoutes` and route definitions.
- API factory registrations.
- Sidebar/navigation.
- `app.extensions` in `app-config` files.
- `app.packages` `include`/`exclude`.
- Route references and external route bindings.
- Custom frontend modules in `packages/app` or `plugins/`.

If a plugin was only loaded via feature discovery, the dependency in `packages/app` may be its sole registration point. If the app uses manual features or legacy wiring, there are also imports and routes to remove.

### 3.3. Finding Backend Registration Points

Check:

- `packages/backend/package.json`.
- `packages/backend/src/index.ts`.
- `backend.add(import(...))` in the new backend system.
- Plugin registrations in the legacy backend system.
- Backend module registrations.
- Custom backend routers, services, or extension points.
- Scheduled tasks and event handlers.
- Proxy routes.
- `app-config.yaml` and `app-config.<environment>.yaml`.
- Permission policies and permission definitions.

A backend plugin and a backend module may be separate packages. If you only want to remove an extension module, do not remove the underlying plugin it extends.

### 3.4. Finding API and Type Consumers

A package may be imported by other packages even when its own page is no longer displayed. Search for:

- API references and API factories.
- Types/interfaces imported from common packages.
- Entity predicates or helpers.
- Route references.
- Scaffolder actions and template steps.
- Search collators/result renderers.
- Catalog processors/providers.
- Permission names and policy rules.
- Tests, mocks, and fixtures.

Only remove a library when no packages depend on it. For example, a common package may be shared by other frontend and backend plugins.

### 3.5. Finding Configuration and Metadata

Inspect these files:

~~~text
app-config.yaml
app-config.local.yaml
app-config.production.yaml
packages/app/package.json
packages/backend/package.json
packages/app/src/App.tsx
packages/backend/src/index.ts
catalog-info.yaml
~~~

Additionally, check Catalog descriptors for Components, APIs, Systems, and Resources that may contain plugin annotations. Do not delete annotations just because a package was removed; verify no other integration still reads that key.

You can use ripgrep across the repository:

~~~bash
rg -n "plugin-example|examplePlugin|exampleApiRef|example.org/" packages plugins app-config*.yaml
~~~

Substitute the example strings with actual package names, plugin IDs, API refs, annotation prefixes, and config keys. Inspect every match to separate active code from old docs or irrelevant test fixtures.

## 4. Removing Frontend Plugins

The removal steps depend on your application's frontend system.

### 4.1. New Frontend System with Feature Discovery

In an app using:

~~~yaml
app:
  packages: all
~~~

Backstage automatically discovers frontend plugins from the app package's dependencies. To remove a plugin, remove the dependency from `packages/app`:

~~~bash
yarn --cwd packages/app remove @backstage/plugin-example
~~~

If the plugin has a frontend helper package used exclusively by that plugin, remove it as well after confirming no other consumers exist:

~~~bash
yarn --cwd packages/app remove @backstage/plugin-example-react
~~~

Next, verify:

- No manual imports of the package remain.
- No extension config for the plugin remains.
- No route bindings serving only that plugin remain.
- No API factories serving only that plugin remain.
- No custom-built pages or navigation items remain.
- No custom entity tabs/cards imported from the plugin remain.

If the app uses an `include` filter instead of `packages: all`, review the list of permitted packages. You do not need to add `exclude` for a package already removed from dependencies.

### 4.2. New Frontend System with Manual Features

If the app installs plugins via `features` in `createApp`:

~~~tsx
import { createApp } from '@backstage/frontend-defaults';
import catalogPlugin from '@backstage/plugin-catalog/alpha';
import examplePlugin from '@backstage/plugin-example/alpha';

const app = createApp({
  features: [catalogPlugin, examplePlugin],
});

export default app.createRoot();
~~~

To remove it, delete the import and remove `examplePlugin` from `features`:

~~~tsx
import { createApp } from '@backstage/frontend-defaults';
import catalogPlugin from '@backstage/plugin-catalog/alpha';

const app = createApp({
  features: [catalogPlugin],
});

export default app.createRoot();
~~~

If the package is still auto-discovered from dependencies, removing the manual import alone may not remove the plugin. Check both dependencies and feature discovery.

### 4.3. Legacy Applications

Legacy applications typically register plugins in `App.tsx`, `EntityPage`, `EntityLayout`, or `FlatRoutes`.

Example before removal:

~~~tsx
import { ExamplePage } from '@backstage/plugin-example';
import { EntityExampleContent } from '@backstage/plugin-example';

const routes = (
  <FlatRoutes>
    <Route path="/example" element={<ExamplePage />} />
  </FlatRoutes>
);

const entityPage = (
  <EntityLayout.Route path="/example" title="Example">
    <EntityExampleContent />
  </EntityLayout.Route>
);
~~~

When removing the plugin:

1. Remove imports of `ExamplePage` and `EntityExampleContent`.
2. Remove the `/example` route if used solely by that plugin.
3. Remove the corresponding `EntityLayout.Route`.
4. Remove related cards, switch predicates, and helper imports.
5. Remove API factories used solely by the plugin.
6. Check navigation and external route bindings.
7. Remove the package dependency from `packages/app`.

Do not delete a route solely because its name matches the plugin. The app might use that route for a custom page. Inspect the actual rendered component before removing.

### 4.4. Checking Routes and External Route Bindings

A plugin may declare routes that other plugins link to. When removing a plugin, verify whether any consumer plugins still rely on those route references.

If an old route needs to redirect to a replacement page, keep an intentional redirect in `app/routes` or router configuration. Do not leave users hitting broken links after a page is removed.

If a plugin was previously migrated from a legacy route to a native extension in the new frontend system, migration docs advise verifying the new extension works before deleting legacy routes, page imports, and wiring. That principle also helps during removal: identify the exact registration currently serving the active route before deleting code.

## 5. Removing Backend Plugins or Modules

Frontend and backend are installed independently. Removing the frontend does not automatically stop running backend endpoints, scheduled tasks, or integrations.

### 5.1. New Backend System

Example backend registration:

~~~ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-example-backend'));
backend.add(import('@backstage/plugin-catalog-backend'));

backend.start();
~~~

To remove the plugin, delete its registration:

~~~ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-catalog-backend'));

backend.start();
~~~

Then remove the package from the backend workspace:

~~~bash
yarn --cwd packages/backend remove @backstage/plugin-example-backend
~~~

If the plugin has separate modules, remove the corresponding module registrations and dependencies. Keep the underlying backend plugin if other modules or core capabilities still use it.

### 5.2. Legacy Backend System

In the legacy backend, plugins are typically set up in `packages/backend/src/plugins` or separate plugin files and wired into the backend. Remove:

- Plugin imports in the backend entry point.
- `createRouter` or plugin initialization used only by that plugin.
- Dedicated mount paths and middleware.
- Package dependencies in `packages/backend`.
- Plugin-specific config.
- Dedicated permission policies and scheduled tasks if no consumers remain.

Do not delete a router file if other plugins still import it or it contains reused logic.

### 5.3. Removing a Backend Module Extending Another Plugin

Some packages are modules rather than standalone plugins—for example, a module adding an entity provider or processor to the Catalog.

Registration:

~~~ts
backend.add(import('@backstage/plugin-catalog-backend'));
backend.add(
  import('@backstage/plugin-catalog-backend-module-example'),
);
~~~

If removing only the extension module:

~~~ts
backend.add(import('@backstage/plugin-catalog-backend'));
~~~

Keep the base Catalog plugin. Verify whether the module provides processors, providers, actions, routes, or extension points needed by other workflows.

### 5.4. Scheduled Tasks and Workers

Backend plugins can register scheduled tasks. Once the module/plugin is no longer initialized, its task runner typically is not registered on the next restart. Still, check:

- Whether task records remain in the database.
- Whether another worker/service continues processing tasks.
- Whether external jobs remain scheduled in another system.
- Whether webhooks or queue subscriptions remain configured.

Never drop the Scheduler's shared task table just to clean up one plugin. Follow plugin or Scheduler guidance to handle individual records if truly necessary.

## 6. Removing Config Without Breaking Shared Integrations

A plugin often requires keys in `app-config.yaml`, yet some configurations are shared across multiple plugins.

### 6.1. Deleting Plugin-Specific Config

Example plugin-specific configuration:

~~~yaml
example:
  baseUrl: https://example.internal
  apiToken: ${PLUGIN_TOKEN}
  projectKey: payments-api
~~~

When removing the plugin, inspect and delete keys dedicated exclusively to it from:

- `app-config.yaml`.
- `app-config.local.yaml`.
- `app-config.production.yaml`.
- Secret manager references.
- Kubernetes ConfigMaps/Secrets.
- Helm values or deployment manifests.
- CI/CD variables.
- Backend environment variables.

Do not leave unused tokens provisioned or rotating unnecessarily. However, before deleting a secret, confirm no other service or plugin uses the same credential.

### 6.2. Do Not Blindly Delete Shared Integrations

For example, a GitHub integration might be used by:

- Catalog URL Reader.
- Scaffolder publish actions.
- GitHub authentication.
- Search collators.
- Plugins displaying repository metadata.

Removing one GitHub-related plugin does not mean deleting all of `integrations.github` or `auth.providers.github`.

Identify remaining consumers. Only delete host entries, tokens, or OAuth apps when nothing else uses them and the credential owner confirms.

### 6.3. Proxies and Backend Base URLs

Some plugins call external systems via proxy configuration:

~~~yaml
proxy:
  endpoints:
    /example-api:
      target: https://example.internal/api
      changeOrigin: true
~~~

Proxy configurations may be used by the frontend app or other plugins. Before deleting:

- Locate all places calling the proxy path.
- Check API factories and environment configs.
- Verify no apps or automations still use the path.
- Remove the plugin-specific route once the last consumer is gone.

### 6.4. Checking the Config Schema

Backstage configuration schemas can be contributed by installed packages. After changing dependencies, run this command to generate config docs for the current application:

~~~bash
yarn backstage-cli config:docs
~~~

Compare output before and after to see which keys remain valid and which are no longer declared by any package. Do not assume configuration is completely clean simply because the backend starts; an unused leftover key may not fail immediately.

## 7. Assessing Catalog Metadata and Annotations

Plugins may require annotations on Catalog entities to bind external data to Components, APIs, or Resources.

Example:

~~~yaml
metadata:
  annotations:
    example.org/project-key: payments-api
    github.com/project-slug: acme/payments-api
~~~

When removing a plugin:

1. Search for the annotation key across all Catalog descriptors.
2. Identify which plugins read each key.
3. Check whether templates or automations generate that annotation.
4. Check whether other plugins use the same key.
5. Delete the annotation only when no consumers remain and entity owners agree.
6. Retain business metadata that holds value independent of the plugin.

An annotation may be used by another plugin or external CI process. Do not delete it merely because the prefix looks like a product name.

### 7.1. Catalog Entities and Source Data

Removing a plugin that displays SonarQube data does not mean deleting the Component from the Catalog or the SonarQube project. The entity still models software and ownership. The external project may still be used by scanners or pipelines.

If a plugin previously created Catalog entities via processors or providers, determine whether those entities are owned solely by the plugin or managed by another source. Never delete entities just because a frontend plugin stopped displaying them.

### 7.2. Software Templates and Scaffolder Actions

Plugins can register custom Scaffolder actions. Template YAML may invoke an action by ID, for example:

~~~yaml
steps:
  - id: createResource
    name: Create resource
    action: example:resource:create
~~~

If removing the package providing the action:

- Find all templates calling that action ID.
- Replace with an equivalent action or remove the step.
- Update template documentation.
- Test Software Template forms and dry-runs.
- Check whether the action is called by automations or other template repositories.

If left unaddressed, templates may still appear in the Catalog yet fail at execution time when the action is no longer registered.

## 8. Assessing Data Remaining After Removal

Uninstalling packages only changes running software. Data may persist across multiple stores.

| Data location | Examples | What to verify |
| --- | --- | --- |
| Backstage database | Plugin tables, migration metadata, cached records | Does the plugin have its own schema; what are retention requirements? |
| Search engine | Collator-generated documents, indexes per document type | Are there stale indexes or documents needing rebuild/cleanup? |
| Object storage | TechDocs sites, reports, attachments, or artifacts | Do buckets/prefixes still have consumers? |
| Catalog | Annotations, entities, locations, provider data | Who owns the entities and which sources still manage them? |
| External tools | SonarQube projects, GitHub Apps, webhooks, OAuth apps | Did the plugin create resources or only read them? |
| Cache | Redis, in-memory caches, CDNs | What are TTLs and invalidation behavior? |
| Queue/event systems | Subscriptions, topics, webhook deliveries | Are there other consumers or producers? |
| Secret stores | API tokens, client secrets, service accounts | Are credentials shared? |

### 8.1. Databases Are Not Automatically Deleted on Package Removal

The Backstage Database Service provides isolated database connections per plugin ID to avoid table collisions across plugins. However, the framework does not manage all schema migrations or assume data should be deleted when a package is removed.

Therefore:

- Check whether the plugin uses the Database Service or a standalone database.
- Inspect migration scripts and table prefixes.
- Determine whether data must be retained for audit or recovery.
- Take backups before any deletion.
- Use plugin-supported migration/cleanup procedures if provided.
- Never drop a shared database or shared tables simply because one plugin was removed.

If data deletion is needed, execute it as a separate reviewed change with backups and owner sign-off. Never bundle database drops into an irreversible dependency removal commit.

### 8.2. Search Indexes and Collators

If a plugin contributed a Search collator, removing the backend module stops registering the collator on future restarts. However, do not assume every search engine automatically deletes old indexes when a collator disappears.

Check:

- Document types and index names created by the collator.
- Active search engine.
- Whether other collators share the same document type.
- Whether stale results still appear.
- How to delete/rebuild indexes for your engine and plugin version.
- Whether frontend result renderers remain registered.

If a search index holds only data from the removed collator, plan cleanup or reindexing per engine instructions. Never delete shared Catalog/TechDocs indexes or indexes belonging to other collators.

### 8.3. Object Storage and TechDocs

If a plugin published files or reports to S3/GCS/Azure Blob, removing the package does not delete buckets or objects. Verify prefixes, retention, public/private access, and remaining consumers.

For TechDocs, a stored site may still be needed by Catalog entities even if a specific frontend extension was removed. Do not delete TechDocs buckets when only retiring a single display plugin.

### 8.4. Resources in External Systems

Plugins may be read-only or may provision resources. Distinguish:

- **Read-only integration:** removing the connector does not modify the source system.
- **Managed integration:** the plugin may have created webhooks, OAuth apps, service accounts, subscriptions, or resources.
- **Provisioning workflow:** the plugin may have created cloud resources or repositories via Scaffolder.

Clean up external resources only after confirming owners, impact, and retention. Removing a Backstage plugin does not automatically revoke GitHub Apps, webhooks, SonarQube projects, or cloud resources.

## 9. Checking Remaining Dependencies

After removing registrations, inspect the workspace dependency graph.

### 9.1. Removing from the Right Workspace

For example, when frontend packages live in `packages/app` and backend packages live in `packages/backend`:

~~~bash
yarn --cwd packages/app remove @backstage/plugin-example
yarn --cwd packages/backend remove @backstage/plugin-example-backend
~~~

If a package is declared in another workspace, target that exact workspace. Do not remove dependencies from the root `package.json` if they are actually managed in `packages/app` or `packages/backend`.

### 9.2. Keeping Shared Libraries Still in Use

Suppose plugin A and plugin B both import a common package. When removing plugin A, plugin B still needs the common package.

Before removing:

- Search for imports across all workspaces.
- Inspect each workspace's `package.json`.
- Check `peerDependencies` and transitive dependencies.
- Check internal custom plugins.
- Check tests, build scripts, and generated code.

Do not delete a package solely because its name resembles the removed plugin.

### 9.3. Local Workspace Packages

If the plugin is an internal package in `plugins/example`:

- Remove imports/registrations and dependencies first.
- Confirm no packages still depend on it.
- Check workspace globs in the root `package.json`.
- Delete the package directory only if the organization decides to retire the source code.
- Preserve git history or tags if needed for audit and rollback.

Do not delete package source code simply because production no longer installs it. Teams may wish to retain code for reuse or reference.

## 10. Controlled Plugin Removal Workflow

A practical workflow for DEVOPS_BACKSTAGE:

### Step 1 — Record Rationale and Owner

Document the plugin being removed, rationale, users, technical owner, and target date. Identify a replacement if the plugin serves an essential capability.

### Step 2 — Build a Dependency Inventory

List frontend/backend packages, modules, API factories, routes, extensions, config, permissions, annotations, template actions, scheduled tasks, and external resources.

### Step 3 — Trial Disable

Turn off pages/cards/tabs via extension config or remove them from entity pages in staging. Monitor feedback and check consumers.

### Step 4 — Remove Frontend Wiring

Remove dependencies and registrations. Check routes, navigation, API factories, entity content, extension config, and external route bindings.

### Step 5 — Remove Backend Wiring

Remove backend module/plugin registrations, package dependencies, endpoints, scheduled tasks, config, and unused permissions.

### Step 6 — Clean Metadata and Templates

Review annotations, Catalog descriptors, Scaffolder templates, Search result renderers, permission policies, and documentation.

### Step 7 — Assess Data

Inventory databases, Search indexes, object storage, caches, queues, secrets, and external resources. Decide what to keep, archive, or delete per retention policy.

### Step 8 — Install Dependencies and Build

Run `yarn install` to update the lockfile. Then build frontend/backend and run relevant tests.

### Step 9 — Test in Staging

Verify app startup, Catalog entity pages, Search, Scaffolder, auth, APIs, and consumer plugins continue working.

### Step 10 — Deploy and Monitor

Deploy via the release process. Monitor backend startup, route errors, 404 APIs, permission logs, task failures, and owner feedback.

### Step 11 — Post-Stabilization Cleanup

Clean up databases/indexes/object storage/secrets only after confirming zero remaining consumers and compliance with retention policies. Execute via a separate change with backups and a rollback plan.

## 11. Example: Removing a SonarQube Plugin from DEVOPS_BACKSTAGE

Suppose an organization replaces SonarQube with another code quality platform and wants to remove the old SonarQube plugin.

### 11.1. Inventory

Locate:

- SonarQube frontend package.
- SonarQube backend package.
- `EntitySonarQubeCard` and predicates.
- `sonarqube.org/project-key` annotations.
- `baseUrl`, `apiKey`, and `authType` config.
- `SONARQUBE_API_KEY` secret.
- SonarQube API proxy or custom API factory.
- Tests, documentation, and dashboard links.

### 11.2. Remove Frontend

Remove the card from `EntityPage` or remove the frontend plugin dependency per your frontend system. If using feature discovery, remove the dependency from `packages/app`. If using legacy `App.tsx`, remove imports, `EntitySwitch`, and card JSX.

### 11.3. Remove Backend

Remove backend module registrations and package dependencies. If the organization wrote a custom backend plugin to call SonarQube, check endpoints and other consumers before deleting.

### 11.4. Clean Up Config and Metadata

Remove SonarQube configuration across Backstage environments once zero consumers remain. Delete the token from the secret store if it served only the retired integration.

Locate project key annotations across Catalog descriptors. If the new code quality platform does not use that annotation, remove it after owner confirmation. If data is still needed for other reporting, retain metadata following appropriate conventions.

### 11.5. Preserve Source Data and Audit History

Do not delete SonarQube projects or analysis history simply because Backstage no longer displays them. Source systems may still be used by CI, audits, or quality teams. Retiring projects follows the SonarQube owner's separate workflow.

## 12. Post-Removal Testing

### 12.1. Build and Static Checks

Depending on monorepo scripts, run:

~~~bash
yarn install
yarn tsc
yarn build:app
yarn build:backend
~~~

Some repositories use different build scripts or run at the package level. Check actual scripts in the root `package.json` and workspaces before running.

Passing builds only prove the code compiles against the current dependency graph. Additional runtime checks are required to verify registrations and behavior.

### 12.2. Frontend Checks

- Plugin page no longer appears in navigation.
- Old routes return not-found or an intentional redirect.
- Entity pages no longer show the plugin tab/card.
- Zero React runtime errors or extension resolution errors.
- Zero API factories missing dependencies.
- Other plugins continue rendering properly.

### 12.3. Backend Checks

- Backend boots cleanly.
- Removed plugin's endpoints are no longer mounted.
- Plugin's scheduled tasks are no longer registered.
- Other plugins are not missing extension points/modules.
- Zero config schema errors from leftover or invalid keys.
- Other plugin databases continue operating.

### 12.4. Related Feature Checks

For DEVOPS_BACKSTAGE, check at a minimum:

- Catalog index and entity details.
- TechDocs reader.
- Search results.
- Scaffolder templates and actions.
- Authentication and permissions.
- GitHub/SCM integrations.
- Other plugins sharing APIs or config.
- Whether CI/CD workflows call removed endpoints/plugins.

### 12.5. Checking Residual Data

Use reports or read-only queries to confirm:

- Whether plugin-specific tables still exist.
- Whether Search indexes still contain old document types.
- Whether object storage still holds old prefixes.
- Whether secrets were properly revoked.
- Whether external webhooks/OAuth apps remain active.
- Which entities still hold old Catalog annotations.

Never run `DELETE`/`DROP` statements just to inspect data. Perform inventory and read-only checks first.

## 13. Rollback When Plugin Removal Causes Errors

A plugin removal change still needs a rollback plan, especially if undiscovered consumers exist.

Common scenarios:

| Post-deploy failure | Cause | Rollback path |
| --- | --- | --- |
| Backend fails to start | Removed module still required via extension point by another plugin | Restore dependency and registration |
| Frontend build fails | Imports of deleted package's APIs/components remain | Temporarily restore package or remove consumer properly |
| Entity page errors | Component or predicate still references plugin | Restore package and wiring, then address consumer |
| Incorrect Search results | Custom result item/collator removed out of sync | Restore module or complete planned index cleanup |
| Scaffolder task fails | Template still calls removed action | Restore action or update template compatibly |
| API 404 | Another integration still calls old endpoint | Restore backend route or migrate consumer |
| Unreadable data | Database/objects deleted before verification | Restore from backup per data recovery procedure |

Keep a commit or release capable of restoring dependencies, registrations, and configuration. If data has already been deleted, rolling back code is insufficient; backups and matching restore procedures are required.

## 14. Troubleshooting

| Symptom | Common cause | How to resolve |
| --- | --- | --- |
| Plugin still appears after removing import | Feature discovery still finds package in dependencies | Check `packages/app/package.json` and `app.packages` |
| Page disappears but backend still runs | Only frontend was removed | Remove backend registration/package if no consumers remain |
| Build reports module not found | Imports remain or package dependency removed too early | Search entire workspace and restore needed dependency |
| Old route remains accessible | Route declared in another file or redirect | Search `FlatRoutes`, route refs, and `app/routes` |
| Extension config has no effect | Plugin package removed or wrong extension ID | Clean old config and inspect app config |
| Backend fails to start | Another module requires removed extension point | Restore module or remove/migrate consumer |
| Plugin config keys still present | Config not cleaned across environments | Audit `app-config.*` and config docs |
| Catalog entities retain old annotations | Plugin does not modify descriptors automatically | Check consumers then update Catalog sources |
| Scaffolder template fails | Action ID belonged to removed plugin | Search action IDs across template repositories |
| Search still returns stale results | Indexes do not auto-purge on package removal | Inspect document types and run controlled rebuild/cleanup |
| Database still has tables | Removing package does not run cleanup migrations | Check plugin migrations and retention policy |
| External webhooks keep firing | Plugin was only a consumer; webhook managed outside Backstage | Identify owner and revoke in source system |
| Token remains in secret store | Secret may be shared by another integration | Check consumers before revoking |
| Other plugins break | Shared API/common package/config removed | Inspect dependency graph and restore shared dependency |

### 14.1. Plugin Still Appears Despite Removing Registration

In the new frontend system, check feature discovery. If `packages/app` still depends on the package, the app may auto-discover and install the plugin.

For manual installations, check the `features` array. For legacy apps, check `App.tsx`, routes, and `EntityPage`.

### 14.2. Backend Fails After Removing a Module

A module may supply an extension point or service used by another plugin. Read consumer module dependency declarations and check backend startup logs. If another plugin still requires that module, keep it or replace the extension before removing.

### 14.3. Stale Data Remains in Search

Identify the engine, document type, and collator that generated the data. Removing a frontend result item only changes rendering; it does not delete documents from the index. Follow engine-specific cleanup/reindexing instructions after confirming no other consumers use that index.

## 15. Production Checklist

- [ ] Documented removal rationale and owner confirmation.
- [ ] Identified plugin packages, modules, and shared libraries.
- [ ] Listed frontend/backend registrations.
- [ ] Located routes, entity tabs/cards, API factories, and route references.
- [ ] Checked feature discovery and manual feature lists.
- [ ] Checked `backend.add` registrations or legacy plugin setups.
- [ ] Checked Scaffolder actions, templates, Catalog processors/providers, and Search collators.
- [ ] Checked permission definitions and policy rules.
- [ ] Audited `app-config` across all environments.
- [ ] Verified whether integrations/credentials are used by other plugins.
- [ ] Checked annotations and Catalog metadata.
- [ ] Inventoried databases, Search indexes, object storage, caches, queues, and external resources.
- [ ] Backed up before data cleanup.
- [ ] Removed packages from the right Yarn workspaces.
- [ ] Ran install, typecheck, app/backend builds, and relevant tests.
- [ ] Tested Catalog, TechDocs, Search, Scaffolder, auth, and consumer plugins.
- [ ] Verified old backend endpoints/routes are no longer called.
- [ ] Maintained a rollbackable release/commit.
- [ ] Reviewed data cleanup separately under retention policy.
- [ ] Revoked secrets and external integrations after confirming zero remaining consumers.

## 16. Lab Exercise for DEVOPS_BACKSTAGE

The Platform team decides to retire an old code quality plugin and replace it with another solution. The old plugin includes a frontend card, backend API, Component annotations, and a service account token.

Plan the removal in staging:

1. Identify frontend, backend, and shared library packages.
2. Locate all imports, registrations, routes, API factories, and extension configs.
3. Determine whether the plugin has backend modules, scheduled tasks, or custom permissions.
4. Search Components for annotations and check whether templates auto-generate them.
5. Verify whether GitHub/SCM integrations or proxies are used by other plugins.
6. Disable the card in staging and gather feedback from owners.
7. Remove frontend dependencies and wiring.
8. Remove backend registrations/packages and plugin-specific config.
9. Check whether the plugin has database tables, Search indexes, or object storage data.
10. Determine whether the old quality platform is still used by CI or audits.
11. Build and test Backstage.
12. Test Catalog, TechDocs, Search, Scaffolder, and consumer plugins.
13. Create a rollback plan.
14. Only after staging stabilizes, open a separate change to archive or delete leftover data per retention policy.

**Reference hints:**

- With feature discovery, a dependency in `packages/app` can automatically register a frontend plugin.
- Setting an extension to `false` only disables the extension; the package remains.
- Backend plugins and backend modules must be detached separately.
- Never delete shared integrations or common packages if consumers remain.
- Removing packages does not delete database schemas, Search indexes, or external resources.
- Annotations should only be deleted once no plugins/automations use them.
- Check API factories, Scaffolder actions, and permission policies to prevent runtime failures.
- Retain backups and a rollback path before data cleanup.

## 17. Key Takeaways

- Disabling an extension, uninstalling packages, and cleaning up data are three distinct operations.
- The new frontend system can auto-discover plugins from dependencies when feature discovery is enabled.
- Legacy apps require removing imports, routes, entity tabs/cards, and API factories.
- Backend plugins/modules have separate registrations and dependencies.
- Config, permissions, proxies, annotations, and Scaffolder actions may still reference a removed plugin.
- Shared integrations and shared libraries should only be removed when zero consumers remain.
- The Backstage Database Service does not drop schemas/data when packages are removed.
- Search indexes and object storage may retain data after a plugin stops running.
- Resources in GitHub, SonarQube, clouds, or billing systems are not deleted automatically.
- Test builds, runtime behavior, and consumers after removal.
- Data cleanup requires its own owner, backup, retention policy, and rollback plan.
- Successful plugin removal means the application no longer depends on that plugin while all remaining capabilities continue operating properly.

## References

1. [Backstage — Installing Plugins](https://backstage.io/docs/frontend-system/building-apps/installing-plugins/) — dependencies, feature discovery, `include`/`exclude`, and manual installation.
2. [Backstage — Configuring Extensions](https://backstage.io/docs/frontend-system/building-apps/configuring-extensions/) — configuring extensions in `app-config`.
3. [Backstage — Migrating Apps](https://backstage.io/docs/frontend-system/building-apps/migrating/) — removing legacy routes, page imports, route wiring, and checking consumers before deletion.
4. [Backstage — Building Backend Plugins and Modules](https://backstage.io/docs/backend-system/building-plugins-and-modules/) — backend plugins, modules, and registration.
5. [Backstage — Backend Plugin Database](https://backstage.io/docs/backend-system/core-services/database/) — database service, per-plugin database scoping, and migrations.
6. [Backstage — Writing Configuration Files](https://backstage.io/docs/conf/writing/) — `app-config`, package-level config, and the `config:docs` command.
7. [Backstage — App Built-in Extensions](https://backstage.io/docs/frontend-system/building-apps/built-in-extensions/) — disabling extensions and related dependencies.
8. [Backstage — Backend Plugin System](https://backstage.io/docs/backend-system/) — backend packages, plugins, modules, and services.
9. [Yarn — Workspaces](https://yarnpkg.com/features/workspaces) — workspace-scoped dependencies in a monorepo.
10. [Yarn — CLI remove](https://yarnpkg.com/cli/remove) — removing dependencies from a project/workspace.
