# Migrating Legacy Content to the Appropriate Frontend or Backend System

Backstage is evolving its new frontend and backend systems to standardize how plugins declare capabilities, receive dependencies, and extend the portal. Many existing instances still run plugins built on the legacy architecture: the frontend app manually wires plugins, routes, and APIs; the backend initializes plugins via legacy environments and factories; modules access services directly or depend on backend startup internals.

Migrating legacy content is not merely renaming imports. The goal is placing each responsibility in the right system: UI, pages, navigation, and extensions belong in the frontend system; HTTP routes, databases, schedulers, permissions, and integration services belong in the backend system. API and data contracts spanning both sides must remain compatible throughout the transition.

This lesson walks through inventorying legacy plugins, deciding what belongs in the frontend system versus the backend system, designing adapters where needed, rolling out in waves, and removing legacy paths once backed by evidence. Examples illustrate common Backstage patterns; exact APIs may vary by installed package version. Always verify packages and migration guides against your portal's release train.

After completing this lesson, learners will be able to:

- Distinguish the frontend system, backend system, and shared contracts.
- Identify pages, routes, navigation, API clients, and entity extensions in a legacy frontend.
- Identify plugin routers, `PluginEnvironment`, databases, schedulers, and service dependencies in a legacy backend.
- Build an inventory and dependency map prior to migrating.
- Migrate frontend plugins to the extension-based model without unplanned changes to URLs or user experience.
- Migrate backend plugins to the service dependencies and initialization lifecycle of the new backend system.
- Use backend modules or extension points to extend another plugin's behavior.
- Preserve API contracts, permissions, Catalog entities, database schemas, and scheduled tasks.
- Design compatibility adapters, feature flags, and staged rollouts.
- Safely test, observe, roll back, and delete legacy code.

## 1. Understanding the Two New Systems and Responsibility Boundaries

The frontend system and backend system solve two distinct problems. Do not move a frontend component into the backend merely because it calls an API; likewise, never give the frontend direct access to databases or secrets.

### 1.1. Frontend System

The frontend system organizes how the portal declares and composes extensions. A plugin can provide pages, navigation items, entity content, entity cards, API integrations, or other extension points. The app collects features and configures how they appear.

Responsibilities typically belonging to the frontend:

- Pages, routes, and navigation.
- Components, layouts, entity tabs/cards, and search UI.
- Browser-side API clients.
- UI permission checks to show or hide features.
- Extension data and extension inputs.
- Themes, icons, and display configuration.
- Links to TechDocs, Catalog entities, and portal pages.

Frontend permission checks support user experience; the backend must still enforce permissions on every protected operation.

### 1.2. Backend System

The backend system organizes plugins and modules through plugin lifecycles, service dependencies, and extension points. Plugins declare required services and register initialization logic within the backend lifecycle.

Responsibilities typically belonging to the backend:

- HTTP routes and API endpoints.
- Database clients, migrations, and transactions.
- Authentication, authorization, and permission policy enforcement.
- Schedulers, task runners, and background processing.
- Catalog processing, ingestion, and integrations.
- Discovery, configuration, logging, caching, and external services.
- Secret access, outbound networking, and credential handling.
- Metrics, auditing, and backend event handling.

### 1.3. Shared Contracts

Certain surfaces belong exclusively to neither frontend nor backend:

| Contract | What Must Remain Stable |
|---|---|
| HTTP API | URLs, methods, schemas, errors, pagination, and versions |
| Route references | Links connecting pages, navigation, and plugins |
| Entity model | Kind, namespace, name, relations, and annotations |
| Permissions | Actions, resources, policies, and responses |
| Config | Keys, defaults, validation, and secret references |
| Database | Schemas, migration history, and data |
| Events/tasks | Payloads, idempotency, schedules, and retries |
| Identity | User/group entities, ownership, and token claims |

During migration, preserve contracts unless an explicit change is required. If a contract must change, create a separate migration plan and ensure old and new versions operate concurrently during the transition window.

### 1.4. Quick Classification Table

| Legacy Component | Appropriate Target | Rationale |
|---|---|---|
| React pages and routes | Frontend system | Part of UI structure and navigation |
| Navigation items | Frontend system | Belongs to portal composition |
| Entity tabs/cards | Frontend system | Entity display extensions |
| Browser API clients | Frontend system | Calls backend via public contracts |
| HTTP routers | Backend system | Serves APIs and handles requests |
| Database access | Backend system | Manages data access and transactions |
| Scheduled tasks | Backend system or job platform | Runs background processing and coordination |
| Permission policies | Backend system | Enforcement must occur server-side |
| External integration secrets | Backend system / secret manager | Never expose credentials to the browser |
| Catalog entity YAML | Catalog data contract | Neither UI nor backend plugin code; preserve entity semantics during migration |
| TechDocs Markdown | Documentation content | Keep content intact; update navigation/builds if needed |

## 2. Inventorying Before Migrating

Do not start by swapping all imports. Create an inventory for each plugin documenting functionality, dependencies, consumers, and current state.

### 2.1. Frontend Inventory

Collect:

- Plugin ID and package name.
- `createPlugin`, route references, and routable extensions in use.
- Pages, navigation items, entity content/cards, and search extensions.
- API references, discovery URLs, and config usage.
- App wiring, route mounting, and plugin dependencies.
- UI permission checks.
- Deep links or externally bookmarked URLs.
- Tests, stories, docs, and ownership.

### 2.2. Backend Inventory

Collect:

- Plugin ID and how the backend registers the plugin.
- Routers, middleware, and route paths.
- Plugin environments or legacy service locators.
- Database clients, schemas, migrations, and pools.
- Schedulers/task runners and scopes.
- Authenticators, tokens, permission policies, and identity mapping.
- Catalog processors, entity providers, collators, or integrations.
- Config keys, secrets, external APIs, and network dependencies.
- Metrics, audits, logs, and health checks.

### 2.3. Dependency Map

For each plugin, compile a table:

| Field | Example |
|---|---|
| Plugin | `catalog` |
| Frontend entry | Catalog page, entity page, search |
| Backend entry | Catalog API, entity provider |
| Depends on | Identity, permissions, database, discovery |
| Consumed by | Portal home, scaffolder, custom dashboards |
| Data | Catalog entities and relations |
| External systems | Git provider, Kubernetes, CI |
| Owner | Platform/catalog team |
| Migration target | Frontend system, backend system, or keep as-is |
| Risk | URLs, permissions, data, tasks, runtime |

Do not assume frontend and backend plugins must always migrate simultaneously. They can be released independently if API contracts remain compatible.

### 2.4. Classifying Readiness

| Group | Indicators | Approach |
|---|---|---|
| Ready | Target APIs stable, minimal legacy dependencies | Pilot early |
| Adapter needed | Legacy consumers or extensions remain | Build a compatibility layer |
| Contract change | Requires changing routes, APIs, schemas, or permissions | Dedicated RFC and migration |
| Blocked | Depends on unsupported packages or plugin lacks a replacement | Retain legacy under control; record owner and exit criteria |

## 3. Choosing Migration Order

The frontend and backend systems are separate workstreams that can proceed in parallel, yet require a unified integration plan.

### 3.1. Prioritize Frontend First When

- Backend APIs are already stable with contract tests.
- Pages/navigation can be migrated independently.
- No database or scheduled task changes are required.
- You want to trial the new frontend composition on a small plugin.

### 3.2. Prioritize Backend First When

- The legacy backend relies on unsupported dependencies or is hard to test.
- Permission enforcement, auth, or database lifecycles need standardization.
- Multiple frontend consumers need a unified backend API.
- Background tasks or integrations must be moved out of the frontend.

### 3.3. Migrating Simultaneously

Migrate both frontend and backend in the same wave only when contracts, rollout, and rollback have been verified. For example, a new plugin with no existing consumers can ship end-to-end in a single release. For major production plugins, separating waves generally reduces blast radius.

### 3.4. Do Not Migrate Just for Architecture's Sake

Before starting, identify concrete benefits:

- Reduced coupling and global state.
- Isolated dependencies or lifecycles.
- Improved testability.
- Support for plugin/module composition.
- Reduced overly broad permissions.
- Improved observability and operability.
- Preparation for framework upgrades.

Without clear goals or measurements, rewriting risks introducing regressions without operational gain.

## 4. Migrating Legacy Frontend Plugins

Legacy frontends typically declare plugins, routes, and extensions and assemble them manually in the app. The new frontend system shifts to declaring extensions with explicit metadata and dependencies.

### 4.1. Common Legacy Pattern

A legacy plugin might look conceptually like this:

~~~typescript
// Illustrative legacy style; exact imports and APIs depend on version.
export const reportsPlugin = createPlugin({
  id: 'reports',
  routes: {
    root: reportsRouteRef,
  },
});

export const ReportsPage = reportsPlugin.provide(
  createRoutableExtension({
    name: 'ReportsPage',
    component: () =>
      import('./components/ReportsPage').then(m => m.ReportsPage),
    mountPoint: reportsRouteRef,
  }),
);
~~~

Legacy apps typically mount pages into routes and navigation via centralized configuration. Before migrating, record route paths, route refs, sidebar entries, entity tabs, and API dependencies. Bookmarked URLs or links from TechDocs must continue working or provide redirects.

### 4.2. Mapping to the Frontend System

| Legacy Concept | Frontend System Concept |
|---|---|
| Plugin factory | Frontend plugin/feature |
| Routable extension | Page extension |
| Route mounting in app | Extension routes and app composition |
| Manual sidebar item | Navigation extension |
| Manually attached entity tab/card | Entity content/card extension |
| API ref | Declared API/extension dependency |
| App-level wiring | Feature discovery/composition |
| Plugin config | Frontend config schema / extension config |

API names and extension factories vary across packages and versions. Use this mapping for design, then check the actual APIs for your installed release.

### 4.3. Frontend System Plugin Skeleton

The snippet below merely illustrates the shape of a feature: a plugin declares page/navigation extensions and lets the app compose them. It is not a buildable file as-is because exact factories depend on the frontend system API in your Backstage version:

~~~typescript
// Pseudo-code: replace pageExtension/navigationExtension with the factories
// exported by the frontend system package in your installed release.
export const reportsFrontendPlugin = createFrontendPlugin({
  pluginId: 'reports',
  extensions: [
    pageExtension({
      id: 'reports-page',
      path: '/reports',
      component: ReportsPage,
    }),
    navigationExtension({
      id: 'reports-navigation',
      title: 'Reports',
      path: '/reports',
      icon: ReportsIcon,
    }),
  ],
});
~~~

In a real implementation:

- Use the factories and extension blueprints provided by your installed packages.
- Keep the plugin ID stable if the plugin's identity has not changed.
- Declare route/page metadata per supported APIs.
- Use extension inputs/outputs instead of unpublished internal imports.
- Keep presentation components decoupled from app composition.
- Explicitly declare API dependencies.
- Add tests for extension registration and routes.

### 4.4. Preserving URLs and Route References

URLs are a contract with users and external systems. When migrating pages:

1. Record existing paths and route refs.
2. Identify consumers in navigation, entity links, TechDocs, and external bookmarks.
3. Preserve old paths if the frontend system allows.
4. If paths change, add redirects or compatibility routes.
5. Test direct navigation, page refreshes, and deep links.
6. Verify base paths and reverse proxies in production-like environments.

Do not test only by clicking from the home page; test opening URLs directly in a fresh browser and refreshing the page.

### 4.5. Browser-Side APIs and State

The frontend must only call public APIs through supported clients/services. Never move logic involving secrets, database queries, or privileged access into the browser.

Check:

- Base URLs and discovery.
- Authentication tokens and audiences.
- Error mapping, retries, and timeouts.
- Pagination and filtering contracts.
- Loading, error, and empty states.
- Caching and invalidation.
- UI permissions.
- Telemetry and correlation IDs.

### 4.6. Entity Extensions

If the legacy plugin adds tabs or cards to Catalog entity pages:

- Identify supported entity kinds and `entityRef` formats.
- Preserve visibility conditions based on kind or annotations as needed.
- Preserve links and action behaviors.
- Verify permissions on sensitive entities.
- Never treat user-controlled annotations as authorization evidence.
- Test with entities missing metadata, entities in other namespaces, and entities without read access.

### 4.7. Frontend Configuration

Review:

- `app-config.yaml` and config schemas.
- Routes/paths and feature flags.
- API endpoints and discovery.
- Plugin enable/disable toggles.
- Themes, icons, and navigation.
- Public config versus secrets.

Browser-side config is readable by end users. Never place credentials, sensitive private URLs, or policy secrets into frontend config.

## 5. Migrating Legacy Backend Plugins

Legacy backends typically rely on an environment object carrying logger, config, database, discovery, token manager, and other services. The new backend system encourages plugins to declare dependencies via service references and register initialization in the lifecycle.

### 5.1. Common Legacy Pattern

Legacy code often accepts a `PluginEnvironment`, builds a router manually, and registers the plugin in a backend startup file. Dependencies are passed via the environment object or imported as singletons.

Before migrating, record:

- Router paths and middleware order.
- Auth and permission behavior.
- Database clients and schemas.
- External API clients.
- Scheduler and task registrations.
- Catalog processors and providers.
- Health, metrics, and shutdown behavior.

### 5.2. Mapping to the New Backend System

| Legacy Concept | Backend System Concept |
|---|---|
| Plugin startup registration | `createBackendPlugin` and backend feature registration |
| `PluginEnvironment` | Dependency injection via service references |
| Logger/config/discovery | Core services |
| Plugin database manager | Database service |
| Router factory | HTTP router service and router middleware |
| Plugin extension hooks | Backend modules or extension points |
| Global singletons | Service factories or managed dependencies |
| Startup side effects | `registerInit` lifecycle |
| Scheduled tasks | Scheduler service / task runner |

Do not store dependencies in module-level singletons if the lifecycle requires each backend instance to initialize and shut down independently.

### 5.3. New Backend Plugin Example

This skeleton illustrates the new backend system pattern. Service signatures and router mounting must match your release's packages and APIs:

~~~typescript
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';

export default createBackendPlugin({
  pluginId: 'reports',
  register(env) {
    env.registerInit({
      deps: {
        httpRouter: coreServices.httpRouter,
        logger: coreServices.logger,
        database: coreServices.database,
      },
      async init({ httpRouter, logger, database }) {
        const db = await database.getClient();
        httpRouter.use(createReportsRouter({ logger, db }));
      },
    });
  },
});
~~~

This skeleton highlights three core ideas: the plugin declares dependencies, initializes within the lifecycle, and receives database/logger services via injection. Verify exact imports, database client APIs, and router contracts for your installed version; do not copy into production without compiling and testing.

### 5.4. Registering Backend Features

The backend system lets the backend app add plugins and modules via feature registration, for example:

~~~typescript
const backend = createBackend();

backend.add(import('@backstage/plugin-catalog-backend'));
backend.add(import('@backstage/plugin-scaffolder-backend'));
backend.add(import('./plugins/reports'));

backend.start();
~~~

This example illustrates feature registration; packages may export default features or require different import forms depending on version. Verify package entry points and actual backend startup patterns.

### 5.5. Backend Modules and Extension Points

Use a backend module when extending an existing plugin without forking or editing that plugin's source directly. Examples:

- Adding a catalog entity provider.
- Registering a scaffolder action.
- Adding a permission policy or integration module.
- Adding processors or processor extensions.

A module should declare its `pluginId`, `moduleId`, dependencies, and lifecycle. Never access another plugin's internal state via private path imports. If a plugin lacks a public extension point, consider contributing one upstream or maintaining an owned adapter.

### 5.6. Routers and Middleware

When migrating routers:

- Preserve route paths and response contracts.
- Verify authentication middleware.
- Preserve server-side permission enforcement.
- Preserve CORS, body parsing, rate limits, and request size limits.
- Preserve error mapping and correlation IDs.
- Do not mount routers before required dependencies are ready.
- Close connections and workers on backend shutdown.

Changing middleware ordering can alter security behavior. Write tests for unauthenticated, authenticated-but-forbidden, and authorized requests.

### 5.7. Databases and Migrations

Migrating a backend plugin should not simultaneously introduce breaking schema changes without a dedicated plan:

1. Identify databases, schemas, and migration histories.
2. Preserve the plugin ID and data ownership if functionality remains the same plugin.
3. Run migrations under a single designated owner.
4. Ensure old and new versions can read/write during rollout.
5. Use expand-and-contract for schema changes.
6. Verify connection pool budgets under backend scale surges.
7. Back up/PITR and rehearse prior to destructive changes.
8. Verify data after cutover.

Never wipe a database simply because the backend system changed. A new plugin architecture does not mean legacy data is disposable.

## 6. Migrating Non-Plugin Legacy Content

A portal often holds content and metadata created during the legacy era. Distinguish code migrations from content/data migrations.

### 6.1. Catalog Entities

Catalog entities describe components, APIs, resources, systems, domains, groups, and users. When migrating frontend/backend plugins:

- Keep `kind`, `namespace`, `name`, and `entityRef` unchanged unless there is a deliberate reason to change.
- Preserve `owner`, `lifecycle`, `relations`, and required `annotations`.
- Verify that new processors/providers read the same data sources.
- Avoid creating duplicate entities when running ingestion concurrently.
- Compare entity counts, relations, and processing errors before and after.
- Preserve access controls and permission filtering.

If entity identity must change, create an old-to-new mapping and migrate consumers referencing old `entityRef` values.

### 6.2. TechDocs

Markdown docs do not need to be rewritten merely because the backend or frontend system changed. Check:

- `backstage.io/techdocs-ref` and repository locations.
- `mkdocs.yml`, `nav`, and `docs` directories.
- TechDocs generator/publisher versions.
- Backend publisher/storage configuration.
- Build pipelines and permissions.
- Links from Catalog entities and routes.

If only UI routes change, keep content and links stable. If changing generators or publishers, run a separate migration and compare artifacts before shifting traffic.

### 6.3. Scaffolder Templates and Actions

When migrating the Scaffolder backend:

- Preserve template entities and parameter schemas.
- Verify action IDs, inputs/outputs, and permissions.
- Migrate custom action registrations to the appropriate extension/module APIs.
- Preserve task state and log access per policy.
- Ensure external side effects are idempotent.
- Test existing templates on the new backend.

Do not rename action IDs simultaneously with a backend system migration unless a compatibility mapping exists.

### 6.4. Config and Secrets

Separate public config from secrets. Migrate secrets into a secret manager or Kubernetes Secrets per current procedures; verify service accounts, RBAC, rotation, and auditing. Never write secrets into `catalog-info`, TechDocs, frontend config, or migration reports.

### 6.5. Identity and Permissions

Check user/group entities, provider mappings, ownership resolution, token claims, and permission policies. Do not treat Catalog entity ownership as automatic permission to call every API. When migrating the backend, verify authorization remains enforced server-side.

## 7. Compatibility Layers and Incremental Migration

Not every plugin can migrate immediately. A compatibility layer keeps contracts intact while underlying implementations change.

### 7.1. When to Use an Adapter

- A new frontend must call a legacy backend API temporarily.
- A new backend must serve legacy frontend consumers.
- Another plugin still imports legacy extensions or services.
- Old routes must stay alive while new pages are wired in.
- Database schemas cannot change concurrently.

Every adapter needs an owner, purpose, usage metrics, and a retirement date. An adapter left permanently becomes a second API to maintain.

### 7.2. API Adapters

Example of a new frontend client continuing to call a legacy endpoint:

~~~typescript
export interface ReportsApi {
  listReports(): Promise<Report[]>;
}

export class LegacyReportsApi implements ReportsApi {
  constructor(private readonly fetchApi: FetchApi) {}

  async listReports(): Promise<Report[]> {
    const response = await this.fetchApi.fetch('/api/reports');
    if (!response.ok) {
      throw new Error('Reports request failed: ' + response.status);
    }
    return response.json();
  }
}
~~~

This illustrates a client contract, not a built-in Backstage API. In production code, use the appropriate discovery/auth fetch service rather than hardcoding origins; verify tokens, timeouts, error schemas, and permissions.

### 7.3. Feature Flags for Cutover

Flags can select between old and new implementations:

~~~typescript
const result = useNewReportsBackend
  ? await reportsV2Api.listReports()
  : await legacyReportsApi.listReports();
~~~

This snippet illustrates implementation selection. Feature flags are not security boundaries. Keep a safe default path, log the release/config version, and avoid dual-writing without idempotency and reconciliation.

### 7.4. Strangler Migration

Migrate capabilities incrementally:

1. Establish a stable façade/contract first.
2. Migrate one small route or API to the new implementation.
3. Measure usage, latency, and errors.
4. Migrate the next consumer.
5. Once legacy traffic reaches zero, remove adapters and legacy code.

Do not migrate an entire plugin if individual capabilities can be separated safely.

## 8. Dependency and Package Alignment

Backstage plugins often depend on numerous internal and framework packages. During system upgrades, package version skew can cause type errors, duplicate dependencies, or runtime mismatches.

### 8.1. Checking Packages

- Identify the Backstage app's release version.
- Check plugin peer dependencies.
- Align `@backstage/*` packages along a supported release train.
- Verify frontend/backend system packages are present and compatible.
- Locate private/internal dependencies or deprecated APIs.
- Check for duplicate React or core packages.
- Verify the lockfile and package manager.

Never bump a single framework package just to silence type errors. Read peer dependencies and upgrade guidance first.

### 8.2. API Surface

Prefer public APIs:

- Import from documented package entry points.
- Avoid importing internal files inside `dist` or `src`.
- Do not access internal service registries.
- Do not use global singletons where lifecycle requires dependency injection.
- Do not rely on implementation details of other plugins.

If a public extension point is missing, log the gap and choose an owned workaround rather than introducing new tight coupling.

### 8.3. Build Verification

Run the current repository's commands, for example:

~~~bash
yarn install --immutable
yarn tsc --noEmit
yarn lint
yarn test
yarn build
~~~

These commands are illustrative; monorepos may use different scripts or package managers. Never run commands blindly against production. Record Node versions, package manager versions, lockfiles, and CI outputs.

## 9. Testing Migrations

A migration is complete only when behavior, security, and operations are verified—not simply when TypeScript compiles.

### 9.1. Frontend Tests

- Extensions register and appear properly.
- Page routes work via clicks and direct navigation.
- Deep links and browser refreshes succeed without errors.
- Navigation active states are accurate.
- Entity tabs/cards render conditionally as designed.
- API clients handle auth, timeouts, errors, and pagination.
- Permission UI does not expose unauthorized capabilities.
- Responsiveness, accessibility, and themes show no regressions.

### 9.2. Backend Tests

- Plugins initialize dependencies in the proper lifecycle order.
- Router paths and middleware preserve contracts.
- Unauthorized and forbidden requests are rejected.
- Database clients and migrations work.
- Shutdown cleanly closes connections and tasks.
- Scheduler scoping works properly across multiple replicas.
- Retries and idempotency prevent duplicate side effects.
- Health checks, metrics, and logging are complete.

### 9.3. Contract Tests

Test between the frontend client and backend API:

- Request/response schemas.
- Error status codes and error bodies.
- Pagination, filtering, and sorting.
- Auth token audiences and claims.
- Permission decisions.
- API versioning and backward compatibility.

### 9.4. Integration and End-to-End Tests

Test end-to-end user flows:

1. Open Catalog.
2. Open a Component and its entity tabs.
3. Open TechDocs.
4. Run a Software Template.
5. Verify Scaffolder tasks and actions.
6. Visit the migrated plugin page.
7. Test operations using an unauthorized user.
8. Verify deep links and browser refreshes.

### 9.5. Data Validation

Compare:

- Entity counts and `entityRef` values.
- Owners and relations.
- Required annotations.
- Database row counts and checksums by domain.
- Task execution states.
- Permission decisions.
- Catalog processing errors.

Do not compare totals alone; verify sample records and business invariants.

## 10. Wave-Based Rollout

A sample roadmap for a multi-plugin portal:

| Wave | Scope | Gate |
|---|---|---|
| 0 — Baseline | Inventory, dependency map, tests, and metrics | Owner, rollback, and contracts defined |
| 1 — Foundation | Package alignment, compatibility, and CI | Build and tests pass |
| 2 — Pilot frontend | One low-dependency page/plugin | Routes, extensions, and UX pass |
| 3 — Pilot backend | One simple plugin API | Startup, API, permissions, and DB pass |
| 4 — Integration | Dependent consumers and modules | Contract and integration tests pass |
| 5 — Broad rollout | Remaining plugins in batches | SLOs, error rates, and support load healthy |
| 6 — Cleanup | Remove adapters and legacy wiring | Zero remaining legacy usage |

Do not start the next wave while the previous wave has unresolved severe errors lacking containment.

### 10.1. Backend Canary

- Deploy the new backend to staging.
- Where possible, route a subset of requests or test environment traffic to the candidate backend.
- Monitor startup, API errors, latency, DB pools, and tasks.
- Increase exposure per gates.
- Keep schemas compatible with the old backend during the mixed-version window.

If old and new backends share a DB, test migrations and dual-run behavior before increasing traffic.

### 10.2. Frontend Canary

- Enable features for internal users or a pilot cohort.
- Monitor page loads, JS errors, API errors, and navigation.
- Verify direct links, browser caches, and service workers if used.
- Expand the cohort once UX and contracts stabilize.

Frontend assets may be cached by CDNs or browsers; rollback plans must account for cache invalidation and versioned asset paths.

### 10.3. Gates

Gates should cover:

- Error rates and p95/p99 latency.
- Startup/readiness and restart counts.
- Database connection/pool usage.
- Unexpected permission denials.
- Catalog processing errors.
- Task failure and duplicate counts.
- Frontend JS errors and page load times.
- Developer feedback and support tickets.

## 11. Rollback and Recovery

Rollback must be defined before cutover. Some code changes revert quickly; schemas, data, and external side effects may be irreversible.

### 11.1. Frontend Rollback

- Revert app composition to legacy plugins/extensions if compatibility still holds.
- Restore route and navigation mappings.
- Serve the previous asset version.
- Purge caches selectively if needed.
- Keep backend APIs compatible with both old and new frontend versions.

### 11.2. Backend Rollback

- Roll back images/artifacts to the pinned version.
- Verify the schema remains compatible with the old version.
- Never run destructive down migrations during an incident.
- Keep API contracts compatible.
- Stop new tasks and resolve in-flight tasks via checkpoints.
- Verify pools, health, and error rates.

### 11.3. Data Rollback

If migrations have written data:

- Identify modified records and fields.
- Use backups/PITR or forward repair per the recovery plan.
- Reconcile dual-writes or events.
- Do not delete new data just to fit old code without verification.
- Preserve audit trails and incident evidence.

### 11.4. Rollback Decision Matrix

| Symptom | Priority Action |
|---|---|
| UI broken while backend/API stable | Roll back frontend composition/assets |
| New API failing, schema compatible | Roll back backend artifact or route traffic to old implementation |
| Permission regression | Disable route/action or roll back immediately; verify server enforcement |
| Migration fails before altering schema | Pause rollout; fix with migration owner |
| Migration partially committed | Assess schema/data; do not run down migrations blindly |
| Duplicate tasks | Pause task registration; deduplicate/reconcile side effects |
| DB pool saturation | Reduce concurrency/surge; fix pool budgets before restarting |

## 12. Security and Identity During Migration

System migrations can shift where authentication happens, where permissions are enforced, or how tokens are propagated.

### 12.1. Frontend

- Use public config only.
- Never embed credentials in bundles.
- Use supported API client, discovery, and auth integrations.
- Never rely on hiding UI buttons to protect APIs.
- Do not store tokens longer than needed.
- Handle session expiration and logout properly.

### 12.2. Backend

- Explicitly declare service dependencies.
- Use appropriate identity/token services.
- Enforce permissions at endpoints.
- Verify ownership and resource permissions.
- Apply least privilege to databases and external integrations.
- Inject secrets via a secret manager.
- Audit privileged actions.

### 12.3. Identity Mapping

If changing identity providers or resolvers:

- Keep user/group `entityRef` values stable where possible.
- Check email/username normalization.
- Check group memberships and nested groups.
- Check ownership relations.
- Test disabled users and removed memberships.
- Test permission denial when identity is unresolved.

Do not migrate identity alongside frontend/backend system changes in one step without good reason; separating changes isolates regression causes.

## 13. Post-Migration Observability and Operations

Attach release/version tags to logs, traces, and metrics to distinguish legacy requests from new requests during transition windows.

### 13.1. Backend Signals

- Plugin initialization duration.
- Request rate, error rate, and p95/p99 latency.
- Database pool wait/usage and migration duration.
- Scheduler execution, retries, and duplicates.
- Permission decision counts.
- Catalog ingestion/processing errors.
- Restarts, readiness, and shutdown duration.

### 13.2. Frontend Signals

- Page load and route navigation times.
- JavaScript exceptions.
- API errors by endpoint.
- Extension render failures.
- User cohorts and app versions.
- Direct link and refresh failures.

### 13.3. Migration Progress

Dashboards should indicate:

- Which plugins remain legacy.
- Which plugins migrated frontend/backend.
- Which adapters still receive traffic.
- Which consumers have not migrated.
- Exceptions and blockers.
- Error rates per implementation.
- Cutover and rollback events.

### 13.4. Logs and Correlation

Include request/correlation IDs, plugin IDs, release IDs, and versions in logs. Avoid logging access tokens, secrets, or unnecessary user data. When migrating routers, preserve correlation headers and error schemas so tracing stays intact.

## 14. Common Migration Errors

| Error | Cause | Resolution |
|---|---|---|
| Plugin missing in new app | Feature/extension unregistered or missing dependency | Inspect feature composition and package exports |
| Page in nav, direct link fails | Wrong route mapping or base path | Test route refs, paths, and proxies |
| Entity tab vanishes | Changed extension filter or entity kind condition | Compare conditions and entity metadata |
| API 401/403 post-migration | Changed token audience, identity, or permission policy | Trace auth context and server policies |
| Backend plugin fails to initialize | Unregistered service dependency or init failure | Inspect init logs and dependency graph |
| DB schema mismatch | Migration owner or version mismatch | Compare migration history and schemas |
| Task runs twice | Both legacy and new schedulers registered | Keep one scheduler; deduplicate and check scopes |
| Package build fails | Version skew or private API usage | Align release train and switch to public APIs |
| Frontend bundle bloats | Unnecessary imports or duplicate packages | Inspect bundle and dependency graph |
| Rollback fails | Contract/schema broke compatibility with old version | Design expand-contract and test rollback beforehand |

## 15. Runbook for Migrating a Legacy Plugin

### 15.1. Before Changes

1. Record plugin ID, owner, and version.
2. Read existing code, config, and public APIs.
3. Build a frontend/backend dependency map.
4. Document route, API, permission, database, and task contracts.
5. Capture baseline metrics and tests.
6. Select target system and migration order.
7. Define adapters, feature flags, and rollback plans.

### 15.2. Execution

1. Align package versions.
2. Build the new implementation on a dedicated branch.
3. Keep contracts and data schemas compatible.
4. Migrate one small capability.
5. Write unit, contract, and integration tests.
6. Build app/backend and run static checks.
7. Deploy to staging; verify health and permissions.
8. Pilot with internal users/cohort.
9. Expand per gates.

### 15.3. Post-Cutover

1. Monitor errors, latency, and developer feedback.
2. Verify zero consumers remain on old routes/APIs.
3. Verify task execution and data integrity.
4. Remove adapters after usage stays at zero for an appropriate window.
5. Delete legacy registrations, imports, and configs.
6. Update TechDocs and Catalog metadata.
7. Archive the migration decision and release notes.

### 15.4. Halt or Roll Back When

- Permission regressions or data leaks occur.
- API contracts break critical consumers.
- Database migrations prove incompatible.
- Error rates or latency breach SLOs.
- Task side effects duplicate.
- You cannot observe or identify which implementation is serving traffic.

## 16. Hands-On Lab: Migrating the `Reports` Plugin

Perform this in a Backstage sandbox or experimental branch. Never alter the production app or database without change approval.

### Context

The `Reports` plugin currently uses a legacy frontend page and a legacy backend router. The page displays a list of reports; the backend reads from a database and runs a scheduled task syncing data hourly.

### Part A — Inventory

1. Find the plugin ID, package, and owner.
2. Record route paths, navigation entries, and entity links.
3. Record endpoints, auth/permissions, and response schemas.
4. Record database schemas/migrations and pool configuration.
5. Record scheduled task frequency, scope, and idempotency.
6. Draw a dependency map.

### Part B — Frontend

1. Decouple the page component from app wiring.
2. Define the API contract client.
3. Create the frontend plugin/extension per your lab version's API.
4. Declare page and navigation extensions.
5. Preserve the old route or add a redirect.
6. Test direct URLs, refreshes, permissions, and API errors.

### Part C — Backend

1. Migrate the plugin router to the new backend plugin lifecycle.
2. Declare logger, HTTP router, and database service dependencies.
3. Preserve endpoints and response contracts.
4. Migrate task registration to the appropriate scheduler service.
5. Verify task scoping and idempotency across two replicas.
6. Test authentication, authorization, and graceful shutdown.

### Part D — Rollout

1. Deploy the new backend to staging with a compatible schema.
2. Verify the API contract from the legacy frontend.
3. Deploy the new frontend and verify routes.
4. Pilot with a test user group.
5. Monitor errors, latency, tasks, and DB pools.
6. Execute a rollback drill.
7. Remove adapters only once legacy usage drops to zero.

### Deliverables

- Plugin inventory and dependency map.
- Mapping table from legacy to frontend/backend systems.
- Frontend extension/page/navigation implementation.
- Backend plugin/module implementation.
- API contract and permission tests.
- Database/task compatibility plan.
- Rollout and rollback plan.
- Migration progress dashboard.
- Cleanup checklist.

### Completion Criteria

- Frontend, backend, and shared contracts accurately delineated.
- URLs and API contracts remain stable or have a migration plan.
- Backend permissions enforced server-side.
- Database migrations have a single owner and mixed-version compatibility.
- Scheduled tasks do not duplicate across multiple replicas.
- Tests cover direct routes, APIs, auth, data, and tasks.
- Rollback tested in staging.
- Legacy adapters deleted only after consumer inventories and telemetry confirm zero usage.

## 17. Production Checklist

### Inventory and Design

- [ ] Plugin owner, ID, and version recorded.
- [ ] Frontend/backend/shared responsibilities classified.
- [ ] Route, API, permission, database, and task contracts documented.
- [ ] Dependencies and consumers inventoried.
- [ ] Target system and migration order justified.
- [ ] Adapters assigned owners and cleanup dates.

### Frontend

- [ ] Page/navigation/entity extensions registered.
- [ ] Routes and deep links work.
- [ ] API clients use proper discovery and auth.
- [ ] UI permissions align with server policies.
- [ ] No secrets in bundles or config.
- [ ] Browser refresh/cache and direct URLs tested.

### Backend

- [ ] Plugins/modules declare dependencies via services.
- [ ] Router/middleware contracts preserved.
- [ ] Auth/permissions enforced server-side.
- [ ] Database/migration ownership clear.
- [ ] Pool budgets account for replica surges.
- [ ] Scheduler scope, idempotency, and overlap tested.
- [ ] Shutdown, health, metrics, and logging operational.

### Rollout and Rollback

- [ ] Package versions compatible.
- [ ] Unit, contract, integration, and E2E tests pass.
- [ ] Schemas compatible during mixed-version windows.
- [ ] Canary/bake windows and gates defined.
- [ ] SLOs, permissions, and data integrity monitored.
- [ ] Separate plans exist for frontend, backend, and data rollback.
- [ ] On-call owner and change window assigned.

### Cleanup

- [ ] Legacy usage measured from source and runtime.
- [ ] All consumers migrated.
- [ ] Adapters and duplicate registrations removed.
- [ ] Catalog, TechDocs, and configs updated.
- [ ] Release notes and decision logs archived.

**Operational principle:** Migrate legacy components to the appropriate frontend or backend system by keeping contracts stable, converting one capability at a time, and verifying with telemetry. The frontend owns composition and user experience; the backend owns APIs, data, permissions, and background work. Remove legacy paths only after consumers, data, and rollback safety are verified.
